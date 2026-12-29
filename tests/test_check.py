import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.check import check, tokens, violations

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'benchmarks/config.json').read_text())
CLEAN = '--!strict\nlocal Players = game:GetService("Players")\n'


def rules(source, path='src/Quest.luau'):
    return [message.split()[0] for message in violations(path, source, CONFIG)]


class RuleTests(unittest.TestCase):
    def test_owner_allowed(self):
        self.assertEqual(rules('--!strict\ngame:GetService("DataStoreService")', 'src/server/Services/DataService.luau'), [])
        self.assertEqual(rules('--!strict\nremote.OnServerEvent:Connect(print)', 'src/server/Remotes.luau'), [])

    def test_module_loader_allowed(self):
        source = '--!strict\nrequire(module)'
        self.assertEqual(rules(source), ['ARCH004'])
        self.assertEqual(violations('src/Loader.luau', source, CONFIG | {'module_loaders': ['src/Loader.luau']}), [])

    def test_each_rule_reports_its_own_code(self):
        expected = {
            'game:GetService("DataStoreService")': 'ARCH001',
            'local g = game': 'ARCH002',
            'game:GetService(name)': 'ARCH002',
            'local d = workspace.Parent': 'ARCH002',
            'local d = game:GetChildren()': 'ARCH002',
            'local d = x["GetService"]': 'ARCH002',
            'remote.OnServerInvoke = f': 'ARCH003',
            'loadstring("x")': 'ARCH004',
            'require(123)': 'ARCH004',
            'wait(1)': 'TASK001',
            'local w = wait': 'TASK001',
            '--!nocheck': 'TYPE002',
            'local x: any = 1': 'TYPE003',
            'local x = "open': 'SYNTAX001',
        }
        for source, rule in expected.items():
            with self.subTest(source):
                self.assertEqual(rules(f'--!strict\n{source}'), [rule])

    def assert_rules(self, expected, *sources):
        for source in sources:
            with self.subTest(source):
                self.assertEqual(rules(f'--!strict\n{source}'), expected)

    def test_every_service_lookup(self):
        for name in ('GetService', 'FindService', 'FindFirstChildOfClass', 'FindFirstChildWhichIsA', 'FindFirstAncestorOfClass', 'FindFirstAncestorWhichIsA'):
            self.assert_rules([], f'local d = x:{name}("Humanoid")', f'local d = x:{name}"Humanoid"', f'local {name} = 1')
            self.assert_rules(['ARCH002'], f'local d = x:{name}(kind)', f'local d = x:{name}("a" .. b)', f'local d = x.{name}', f'local d = x:{name}(`a{{b}}`)', f'local d = x["{name}"]')
        for name in ('getService', 'service'):
            self.assert_rules(['ARCH002'], f'local d = x:{name}(kind)', f'local d = game.{name}')
            self.assert_rules([], f'local d = self.{name}', f'local d = x:{name}("Players")', f'local d = "{name}"')

    def test_reaching_game(self):
        self.assert_rules(['ARCH002'], 'f(game)', 'local d = (game).Players', 'local d = game["Players"]', 'local d = Game["Players"]', 'local d = { game }', 'local d = x:IsDescendantOf(game, 1)',
                          'local d = x.IsDescendantOf or game', 'local d = f(1, game)', 'local d = x:FindFirstAncestorOfClass("DataModel")', 'local d = x["a" .. b]')
        self.assert_rules([], 'local d = x:IsDescendantOf(game)', 'local d = x == game', 'local d = x ~= game', 'local d = game == x', 'local d = game ~= x', 'local d = self.game',
                          'local d = game.PlaceId', 'local d = Game.PlaceId', 'local d = "a" .. b', 'local d = { "a" .. b }', 'local d = x["a"]', 'local d = x:FindFirstChild("a")', 'local d = self.game:GetChildren()')
        for name in ('workspace', 'Workspace', 'ServerStorage', 'ServerScriptService', 'ReplicatedStorage'):
            self.assert_rules(['ARCH002'], f'local d = {name}.Parent')
            self.assert_rules([], f'local d = {name}.Map.Parent', f'local d = {name}:FindFirstChild("Parent")', f'local d = {{ {name}, Parent }}')
        for name in ('FindFirstChild', 'FindFirstChildOfClass', 'FindFirstChildWhichIsA', 'WaitForChild', 'GetChildren', 'GetDescendants', 'QueryDescendants'):
            self.assert_rules(['ARCH002'], f'local d = game:{name}("a")')
            self.assert_rules([], f'local d = {{ game == x, {name} }}')

    def test_owned_services_and_remotes(self):
        self.assert_rules(['ARCH001'], 'local d = game.DataStoreService', 'local d = game:GetService("MarketplaceService")', 'local d = game:GetService("InsertService")')
        self.assert_rules([], 'local d: DataStoreService = x', 'local DataStoreService = 1', 'local d = "DataStoreService is owned"')
        self.assert_rules(['ARCH003'], 'local d = remote.OnServerEvent', 'local d = remote["OnServerInvoke"]')
        self.assertIn('only nobody may use InsertService', violations('src/A.luau', '--!strict\ngame:GetService("InsertService")', CONFIG)[0])

    def test_runtime_code(self):
        self.assert_rules(['ARCH004'], 'loadstring("x")', 'local d = getfenv', 'setfenv(1, {})', 'require(123)', 'require(kit)', 'local r = require', 'require(workspace.Kit)', 'require(ReplicatedStorage)', 'require(`{kit}`)', 'require({ script })')
        self.assert_rules([], 'require("./Kit")', 'require"./Kit"', 'require(Kit.Module)', 'require(Kit["Module"])', 'require(Kit:WaitForChild("Module"))', 'require(script)', 'x.require(1)',
                          'require(ReplicatedStorage.Packages.Signal)', 'require(ServerScriptService.Services.DataService)', 'require(ServerStorage:WaitForChild("Kit"))', 'require(game.ReplicatedStorage.Kit)', 'require(game:GetService("ReplicatedStorage").Kit)')

    def test_old_task_functions(self):
        for name in ('wait', 'spawn', 'delay'):
            self.assert_rules(['TASK001'], f'{name}(1)', f'local x = {name}', f'local x\nprint(y, {name})\nlocal z = {name}', f'local x: number\nprint(y, {name})\nlocal z = {name}', f'local x = 1, {name}\nlocal z = {name}', f'local function f() end\nprint(y, {name})\nlocal x = {name}', f'local function f(a: ({name}: number) -> ()) end\nlocal x = {name}')
            self.assert_rules([], f'task.{name}(1)', f'signal:{name}()', f'local x = {{ {name} = 1 }}', f'print(y, {name})', f'local {name} = 1\n{name}(1)', f'const {name} = 1\n{name}(1)', f'local a, {name} = 1, 2\n{name}(1)', f'local a: number, {name} = 1, 2\n{name}(1)', f'for _, {name} in x do local y = {name} end', f'local function {name}() end\n{name}(1)',
                              f'for {name} in x do local y = {name} end', f'local function f(a, {name}) local y = {name} end', f'local f = function({name}: number) local y = {name} end', f'local function f(a: () -> (), {name}) local y = {name} end')

    def test_words_inside_strings_do_not_declare_names(self):
        self.assert_rules(['TASK001'], 'f"local" wait(1)', 'local s = "function"\nprint(y, wait)\nlocal x = wait')
        self.assert_rules([], 'local any\nlocal x = 1')

    def test_any_and_switched_off_checks(self):
        self.assert_rules(['TYPE003'], 'local x: any = 1', 'local x = y :: any', 'type T = { any }', 'type T = { [string]: any }', 'type T = (any) -> number', 'type T = string | any', 'type T = any?', 'type T = any')
        self.assert_rules([], 'local any = 1', 'local function any(x) return x end', 'local x = list:any(f)', 'local x = list.any', 'type T = { any: number }', 'local t = { any = 1 }', 'any.x = 1', 'local any: number = 1')
        self.assert_rules(['TYPE002'], '--!nocheck', '--!nonstrict', '--!nolint LocalUnused', '--! nocheck', 'local x = 1\n--!nocheck')
        self.assert_rules([], '--!native', '-- !nocheck', 'local x = "--!nocheck"')

    def test_unfinished_text_reports_its_line(self):
        for text in ('"open', "'open", '`open', '`a{x', '--[[ open', '[==[ open ]]'):
            messages = violations('src/A.luau', f'--!strict\nlocal x = {text}', CONFIG)
            with self.subTest(text):
                self.assertEqual([message[:24] for message in messages], ['SYNTAX001 src/A.luau:2: '] if text != '`a{x' else [])

    def test_strict_is_required_before_code(self):
        self.assertEqual(rules('local x = 1'), ['TYPE001'])
        self.assertEqual(rules('local x = 1\n--!strict'), ['TYPE001'])
        self.assertEqual(rules('--!strictly\nlocal x = 1'), ['TYPE001'])
        self.assertEqual(rules('-- licence\n--!strict\nlocal x = 1'), [])

    def test_message_names_file_line_and_owner(self):
        for newline in ('\n', '\r\n', '\r'):
            message = violations('src/Quest.luau', f'--!strict{newline}{newline}game:GetService("DataStoreService")', CONFIG)[0]
            self.assertTrue(message.startswith('ARCH001 src/Quest.luau:3: only src/server/Services/DataService.luau may use DataStoreService'), message)

    def test_strings_are_read_as_luau_reads_them(self):
        for source, value in {
            r'"\68ata"': 'Data', r'"\x44ata"': 'Data', r'"\u{44}ata"': 'Data', r'"\Data"': 'Data', '"Da\\z \n ta"': 'Data',
            '[[\nData]]': 'Data', '[==[\r\nData]==]': 'Data', '`Data`': 'Data', r"'it\'s'": "it's", r'"a\nb"': 'a\nb', r'"\u{FFFFFFFF}"': '', r'"\u{10FFFF}"': chr(0x10FFFF), r'"\u{110000}"': '', '"a{b`c"': 'a{b`c', r'`a\{b"`': 'a{b"', r'"\0651"': 'A1',
        }.items():
            with self.subTest(source):
                self.assertEqual(tokens(source), [('string', value, 0)])

    def test_code_inside_interpolated_strings_is_read(self):
        self.assertEqual([token[:2] for token in tokens('`a{x}b` y')], [('built', 'a'), ('name', 'x'), ('built', 'b'), ('name', 'y')])
        self.assertEqual(rules('--!strict\nlocal s = `{ {game.DataStoreService} }` .. `x`'), ['ARCH001'])
        self.assertEqual(rules('--!strict\nlocal s = `{"`"}` .. game.DataStoreService .. `x`'), ['ARCH001'])

    def test_large_hostile_input_is_fast(self):
        for source in ('function ' * 50_000, 'local d = game.DataStoreService\n' * 20_000, '`{' * 200_000, '"' + '\\z  ' * 100_000):
            subprocess.run([sys.executable, '-c', 'import sys, json; from scripts.check import violations; violations("a", sys.stdin.read(), json.load(open("benchmarks/config.json")))'], input=source, text=True, cwd=ROOT, timeout=20, check=True)


class FolderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.write('src/Good.luau', CLEAN)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())

    def rules(self):
        return [message.split()[0] for message in check(self.root, CONFIG)[0]]

    def run_script(self, *arguments):
        return subprocess.run([sys.executable, str(ROOT / 'scripts/check.py'), *arguments], capture_output=True, text=True)

    def test_clean_folder_passes_and_reports_its_count(self):
        result = self.run_script(str(self.root))
        self.assertEqual((result.returncode, result.stdout), (0, 'Guardrail checks passed: 1 files checked.\n'))

    def test_violation_fails_the_command(self):
        self.write('src/Bad.luau', '--!strict\ngame:GetService("DataStoreService")')
        result = self.run_script(str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('ARCH001 src/Bad.luau:2:', result.stdout)

    def test_files_that_cannot_be_reviewed(self):
        for name, content, rule in (
            ('src/Kit.rbxm', 'x', 'FILE001'), ('assets/Kit.RBXMX', 'x', 'FILE001'), ('src/Kit.model.json', '{}', 'FILE001'), ('src/Kit.model.jsonc', '{}', 'FILE001'),
            ('src/Kit/init.meta.json', '{"properties": {"Source": "x"}}', 'FILE001'), ('src/Kit/init.meta.jsonc', '{"properties": {"\\u0053ource": "x"}}', 'FILE001'),
            ('src/Map.rbxl', 'x', 'FILE001'), ('src/Map.rbxlx', 'x', 'FILE001'), ('other/Quest.luau', CLEAN, 'FILE002'), ('.hidden/Quest.lua', CLEAN, 'FILE002'), ('srcs/Quest.LUA', CLEAN, 'FILE002'),
            ('src/Bad.luau', b'\xff\xfel\x00', 'FILE003'), ('src/__pycache__/Quest.luau', 'loadstring()', 'TYPE001'),
        ):
            with self.subTest(name):
                self.write(name, content)
                self.assertEqual(self.rules()[0], rule)
                (self.root / name).unlink()

    def test_git_data_is_skipped_and_order_is_stable(self):
        self.write('.git/Quest.luau', 'x')
        for name in ('b', 'a', 'c'):
            self.write(f'other/{name}/Quest.luau', CLEAN)
        self.assertEqual([message.split()[1] for message in check(self.root, CONFIG)[0]], ['other/a/Quest.luau:', 'other/b/Quest.luau:', 'other/c/Quest.luau:'])
        self.write('src/.git/Quest.luau', 'x')
        self.assertIn('TYPE001', self.rules())

    def test_ordinary_metadata_is_accepted(self):
        self.write('src/Good.meta.json', '{"properties": {"RunContext": "Server"}}')
        self.write('src/Source.luau', '--!strict\nlocal Source = 1')
        self.assertEqual(self.rules(), [])

    def test_byte_order_mark_is_accepted(self):
        self.write('src/Marked.luau', b'\xef\xbb\xbf' + CLEAN.encode())
        self.assertEqual(self.rules(), [])

    @unittest.skipIf(os.name == 'nt', 'links need extra rights on Windows')
    def test_links_are_rejected(self):
        os.symlink('/etc/hostname', self.root / 'src/Link.luau')
        os.symlink('/etc', self.root / 'src/Folder')
        self.assertEqual(self.rules(), ['FILE004', 'FILE004'])

    def test_missing_or_empty_source_roots_fail(self):
        self.assertIn('CONFIG001', check(self.root, CONFIG | {'source_roots': []})[0][0])
        self.assertIn('CONFIG001', check(self.root, CONFIG | {'source_roots': ['gone']})[0][0])

    def test_wrong_arguments_fail(self):
        for arguments in (('--protected',), ('a', 'b'), (str(self.root / 'gone'),)):
            result = self.run_script(*arguments)
            self.assertEqual(result.returncode, 2)
            self.assertRegex(result.stdout, 'does not exist|--protected folder')

    def test_protected_files(self):
        trusted = self.root / 'trusted'
        for name in ('scripts/check.py', 'guardrails.json', 'AGENTS.md', 'src/Quest.luau'):
            self.write(f'trusted/{name}', 'x')
        self.write('trusted/scripts/check.py', (ROOT / 'scripts/check.py').read_bytes())
        self.write('trusted/guardrails.json', json.dumps(CONFIG))
        proposed = self.root / 'proposed'
        shutil.copytree(trusted, proposed)
        self.write('proposed/scripts/__pycache__/check.pyc', 'x')
        self.write('proposed/src/Quest.luau', 'changed')
        command = [sys.executable, '-B', str(trusted / 'scripts/check.py'), '--protected', str(proposed)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout), (0, 'No guardrail files changed.\n'))
        changed = ['.claude/settings.json', '.cursor/rules/a.md', '.github/workflows/a.yml', '.gitmodules', 'benchmarks/a.json', 'guardrails.json', 'scripts/check.py', 'tests/a.py']
        changed += [f'src/{name}' for name in ('.gitattributes', '.luaurc', 'AGENTS.md', 'AGENTS.override.md', 'CLAUDE.local.md', 'CLAUDE.md', 'GEMINI.md', 'a.project.json', 'a.project.jsonc', 'lower/agents.md', 'wally.toml')]
        for name in changed:
            self.write(f'proposed/{name}', 'new')
        (proposed / 'AGENTS.md').unlink()
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual([line.split()[1][:-1] for line in result.stdout.splitlines()], sorted(changed + ['AGENTS.md']))


if __name__ == '__main__':
    unittest.main()
