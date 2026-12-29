"""python scripts/check.py [folder]              check a folder against the rules in guardrails.json
python scripts/check.py --protected folder   list guardrail files that differ from this copy"""
import bisect
import json
import os
import re
import sys
from pathlib import Path

TRUSTED = Path(__file__).resolve().parents[1]
TOKEN = re.compile(r'''
    (?P<space>\s+)
  | (?P<comment>--(?:\[(?P<c>=*)\[.*?\](?P=c)\] | (?!\[=*\[)[^\r\n]*))
  | \[(?P<l>=*)\[(?:\r\n|\n)?(?P<long>.*?)\](?P=l)\]
  | (?P<number>0[xXbB]\w+ | \d[\d_]*(?:\.(?!\.)[\d_]*)?(?:[eE][+-]?[\d_]+)?)
  | (?P<name>[A-Za-z_]\w*)
  | (?P<broken>--\[=*\[ | \[=*\[)
  | (?P<op>\.\.\.? | :: | -> | [=~<>]= | .)
''', re.S | re.X | re.A)
PLAIN = re.compile(r'''[^\\"'`{\r\n]+''')
SKIP = re.compile(r'\\(?:z\s*|u\{|\r\n|.)', re.S | re.A)
ESCAPE = re.compile(r'\\(?:z\s*|x([0-9a-fA-F]{2})|u\{([0-9a-fA-F]+)\}|(\d{1,3})|(\r\n|.))', re.S | re.A)
CONTROL = dict(a='\a', b='\b', f='\f', n='\n', r='\r', t='\t', v='\v')

GAME = {'game', 'Game'}
GAME_CHILDREN = {'workspace', 'Workspace', 'ServerStorage', 'ServerScriptService', 'ReplicatedStorage'}
CHILD_SEARCH = {'FindFirstChild', 'FindFirstChildOfClass', 'FindFirstChildWhichIsA', 'WaitForChild', 'GetChildren', 'GetDescendants', 'QueryDescendants'}
LOOKUPS = {'GetService', 'FindService', 'FindFirstChildOfClass', 'FindFirstChildWhichIsA', 'FindFirstAncestorOfClass', 'FindFirstAncestorWhichIsA'}
OLD_LOOKUPS = {'getService', 'service'}
RUNTIME_CODE = {'loadstring', 'getfenv', 'setfenv'}
REMOTES = {'OnServerEvent', 'OnServerInvoke'}
OLD_TASKS = {'wait', 'spawn', 'delay'}
OPAQUE = ('.rbxm', '.rbxmx', '.rbxl', '.rbxlx', '.model.json', '.model.jsonc')
METADATA = ('.meta.json', '.meta.jsonc')
# These change which code runs, or what agents are told, from any folder.
PROTECTED_ANYWHERE = ('.project.json', '.project.jsonc', '.gitattributes', '.luaurc', 'wally.toml', 'agents.md', 'agents.override.md', 'claude.md', 'claude.local.md', 'gemini.md')


def unescape(match):
    hexadecimal, digits = match[1] or match[2], match[3]
    if hexadecimal or digits:
        code = int(hexadecimal, 16) if hexadecimal else int(digits)
        return chr(code) if code <= 0x10FFFF else ''
    return CONTROL.get(match[4], match[4]) if match[4] else ''


def read_string(source, at, quote):
    """Return where the text stops, and the quote or brace that stopped it ('' if unfinished)."""
    while at < len(source):
        char = source[at]
        if char == quote or char == '{' and quote == '`':
            return at, char
        if char in '\r\n':
            break
        match = SKIP.match(source, at) if char == '\\' else PLAIN.match(source, at)
        at = match.end() if match else at + 1
    return at, ''


def tokens(source):
    """Split Luau into (kind, text, position), so text in comments and strings is never read as code."""
    found, at, braces = [], 0, []
    while at < len(source):
        start, char = at, source[at]
        closes_expression = char == '}' and braces and not braces[-1]
        if char in '"\'`' or closes_expression:
            quote = '`' if closes_expression else char
            at, stop = read_string(source, at + 1, quote)
            if not stop:
                return found + [('broken', '', start)]
            if closes_expression:
                braces.pop()
            built = closes_expression or stop == '{'
            found.append(('built' if built else 'string', ESCAPE.sub(unescape, source[start + 1:at]), start))
            if stop == '{':
                braces.append(0)
            at += 1
            continue
        match = TOKEN.match(source, at)
        kind, at = match.lastgroup, match.end()
        if kind == 'broken':
            return found + [('broken', '', start)]
        if braces and char in '{}':
            braces[-1] += 1 if char == '{' else -1
        if kind == 'long':
            found.append(('string', match['long'], start))
        elif kind != 'space':
            found.append((kind, match[0], start))
    return found


def declared_names(code):
    """Names a file defines itself, so its own wait or delay is not mistaken for the old global."""
    names, in_list, previous = set(), False, ''
    for kind, text, _ in code:
        if kind == 'name' and text in ('local', 'const', 'for', 'function'):
            in_list = True
        elif in_list and kind == 'name' and previous in ('local', 'const', 'for', 'function', ','):
            names.add(text)
        elif in_list:
            in_list = text in (',', ':') or kind == 'name' and previous == ':'
        previous = text if kind in ('name', 'op') else ''
    depth = 0
    in_header = False
    for kind, text, _ in code:
        if kind == 'name' and text == 'function':
            in_header, depth = True, 0
        elif in_header and kind == 'op' and text in '()':
            depth += 1 if text == '(' else -1
            in_header = depth > 0
        elif in_header and kind == 'name' and depth == 1:
            names.add(text)
    return names


def violations(path, source, config):
    found = []
    line_ends = [match.end() for match in re.finditer(r'\r\n|\r|\n', source)]

    def flag(rule, at, message):
        found.append(f'{rule} {path}:{bisect.bisect_right(line_ends, at) + 1}: {message}')

    everything = tokens(source)
    if everything and everything[-1][0] == 'broken':
        flag('SYNTAX001', everything[-1][2], 'this string or comment never ends, so the file cannot be checked.')
    strict = False
    for kind, text, at in everything:
        if kind != 'comment':
            break
        strict = strict or re.match(r'--!strict\s*$', text)
    if not strict:
        flag('TYPE001', 0, 'start the file with --!strict.')
    for kind, text, at in everything:
        if kind == 'comment' and re.match(r'--!\s*(nocheck|nonstrict|nolint)', text):
            flag('TYPE002', at, 'do not switch checks off; fix the error they report.')

    end = [('end', '', len(source))] * 4
    code = end[:2] + [token for token in everything if token[0] != 'comment'] + end
    declared = declared_names(code)
    for i in range(2, len(code) - 4):
        kind, text, at = code[i]
        before = code[i - 1][1] if code[i - 1][0] in ('op', 'name') else ''
        (next_kind, after, _), (second_kind, second, _), (_, third, _) = code[i + 1:i + 4]
        if next_kind in ('string', 'built'):
            after = ''
        member = before in ('.', ':')

        if kind in ('string', 'name'):
            for service, owners in config['service_owners'].items():
                if text == service and path not in owners and (kind == 'string' or before == '.'):
                    flag('ARCH001', at, f'only {" or ".join(owners) or "nobody"} may use {service}; go through the service that owns it.')
            if text in REMOTES and path not in config['remote_owners']:
                flag('ARCH003', at, f'handle remotes in {" or ".join(config["remote_owners"])}, where requests are validated and rate-limited.')
        if kind == 'string' and (text == 'DataModel' or text in LOOKUPS | RUNTIME_CODE or before == '[' and after == '..'):
            flag('ARCH002', at, 'use the plain name in code, so this can be checked.')
        if kind != 'name':
            continue

        plain_call = next_kind == 'string' or after == '(' and second_kind == 'string' and third == ')'
        if member and not plain_call and (text in LOOKUPS or text in OLD_LOOKUPS and (after == '(' or code[i - 2][1] in GAME)):
            flag('ARCH002', at, f'give {text} one plain string, such as {text}("Name").')
        if text in GAME and not member:
            compared = before in ('==', '~=') or after in ('==', '~=')
            ancestry = before == '(' and after == ')' and code[i - 2][1] == 'IsDescendantOf'
            if after not in ('.', ':') and not compared and not ancestry or after in ('.', ':') and second in CHILD_SEARCH:
                flag('ARCH002', at, 'do not index, copy, pass or search game; use game:GetService("Name").')
        if text in GAME_CHILDREN and after == '.' and second == 'Parent':
            flag('ARCH002', at, 'do not reach game through a parent; use game:GetService("Name").')
        if text in RUNTIME_CODE:
            flag('ARCH004', at, f'{text} hides code from review; use a ModuleScript in this repo.')
        if text == 'require' and not member and path not in config['module_loaders']:
            from_path = second_kind == 'name' and second not in ('workspace', 'Workspace') and (third in ('.', ':', '[') or second == 'script')
            if not (next_kind == 'string' or after == '(' and (second_kind == 'string' or from_path)):
                flag('ARCH004', at, 'require a module by its path, not by asset ID or variable; list real module loaders in guardrails.json.')
        if text in OLD_TASKS and not member and text not in declared and (after == '(' or before == '='):
            flag('TASK001', at, f'use task.{text}, or better, wait for the event itself.')
        if text == 'any' and after != '(' and (before in (':', '::') or not member and before not in ('local', 'function') and after not in ('=', '.', ':')):
            flag('TYPE003', at, 'replace any with a real type.')
    return found


def files(root):
    for folder, folders, names in os.walk(root):
        if Path(folder) == root and '.git' in folders:
            folders.remove('.git')
        folders.sort()
        links = [name for name in folders if os.path.islink(os.path.join(folder, name))]
        for name in sorted(names + links):
            path = Path(folder, name)
            yield path.relative_to(root).as_posix(), path


def check(root, config):
    errors, count = [], 0
    roots = config['source_roots']
    if not roots:
        errors.append('CONFIG001 guardrails.json: source_roots is empty, so nothing would be checked.')
    errors += [f'CONFIG001 {name}: this source root is missing.' for name in roots if not (root / name).is_dir()]
    for name, path in files(root):
        lower = name.lower()
        shown = name if name.isprintable() else ascii(name)
        if path.is_symlink():
            errors.append(f'FILE004 {shown}: replace this link with the real file.')
        elif lower.endswith(OPAQUE) or lower.endswith(METADATA) and re.search(rb'Source|\\u', path.read_bytes()):
            errors.append(f'FILE001 {shown}: scripts inside this file cannot be reviewed; commit them as .luau.')
        elif lower.endswith(('.lua', '.luau')):
            if not name.startswith(tuple(f'{folder}/' for folder in roots)):
                errors.append(f'FILE002 {shown}: move scripts under {", ".join(roots) or "a source root"}.')
                continue
            count += 1
            try:
                errors += violations(shown, path.read_bytes().decode('utf-8-sig'), config)
            except UnicodeDecodeError:
                errors.append(f'FILE003 {shown}: save the file as UTF-8.')
    return errors, count


def protected_changes(root, config):
    def snapshot(base):
        return {
            name: os.readlink(path) if path.is_symlink() else path.read_bytes()
            for name, path in files(base)
            if not name.endswith('.pyc') and (name.lower().endswith(PROTECTED_ANYWHERE) or any(name == entry or name.startswith(f'{entry}/') for entry in config['protected']))
        }
    trusted, proposed = snapshot(TRUSTED), snapshot(root)
    return [f'GUARD001 {ascii(name)[1:-1]}: this guardrail file changed, so the owner must review it.' for name in sorted(trusted.keys() | proposed.keys()) if trusted.get(name) != proposed.get(name)]


def main(arguments):
    config = json.loads((TRUSTED / 'guardrails.json').read_text(encoding='utf-8'))
    guard = arguments[:1] == ['--protected']
    paths = arguments[guard:]
    if len(paths) > 1 or guard and not paths:
        print(__doc__)
        return 2
    root = Path(paths[0]).resolve() if paths else TRUSTED
    if not root.is_dir():
        print(f'CONFIG001 {root}: this folder does not exist.')
        return 2
    if guard:
        errors, summary = protected_changes(root, config), 'No guardrail files changed.'
    else:
        errors, count = check(root, config)
        summary = f'Guardrail checks passed: {count} files checked.'
    print('\n'.join(errors) if errors else summary)
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
