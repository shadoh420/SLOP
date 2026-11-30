"""Compare a Tribes 1 mod's .cs scripts with the stock scripts: datablock fields, top-level globals, functions.

  datablocks  field-level diff of '<Kind>Data <name> { field = value; }' blocks
              (rows: kind, name, field, stock, mod, where; plus new and missing datablocks)
  globals     '$Name = value;' assignments outside functions and blocks (rows: status, name, stock, mod, where)
  functions   functions whose body differs from stock, ignoring whitespace and // comments
              (rows: status new/changed/same, name, mod location and line count, stock location)

Usage:
  python tribes-script-diff.py datablocks STOCK_DIR MOD.cs|MOD_DIR [...] > datablocks.tsv
  python tribes-script-diff.py globals    STOCK_DIR MOD.cs|MOD_DIR [...] > globals.tsv
  python tribes-script-diff.py functions  STOCK_DIR MOD.cs|MOD_DIR [...] > functions.tsv

Later files win on a duplicate name. Text only: comments are stripped with a simple // rule (a // inside a
string is cut too), and braces are counted without regard to strings.
"""
import argparse
import re
import sys
from pathlib import Path

BLOCK = re.compile(r'^\s*([A-Za-z]\w*Data)\s+([A-Za-z_]\w*)\s*\{', re.M)
FIELD = re.compile(r'^\s*([A-Za-z_]\w*(?:\[\d+\])?)\s*=\s*(.*?)\s*;', re.M)
ASSIGN = re.compile(r'^\s*(\$[\w:]+(?:\s*\[[^\]]*\])?)\s*=\s*(.*?)\s*;')
FUNCTION = re.compile(r'^\s*function\s+([\w:]+)\s*\(([^)]*)\)', re.M)


def text_of(path):
    return re.sub(r'//[^\n]*', '', path.read_text(errors='replace'))


def scripts(items):
    out = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            out += sorted(p.glob('*.cs'))
        elif p.is_file():
            out.append(p)
        else:
            sys.exit(f'error: no such file or folder: {item}')
    if not out:
        sys.exit(f'error: no .cs files in {", ".join(items)}')
    return out


def datablocks(path):
    text, out = text_of(path), {}
    for m in BLOCK.finditer(text):
        end = text.find('};', m.end())
        body = text[m.end():end if end >= 0 else text.find('}', m.end())]
        fields = {f.group(1).lower(): re.sub(r'\s+', ' ', f.group(2)) for f in FIELD.finditer(body)}
        out[m.group(2).lower()] = (m.group(1), m.group(2), fields, f'{path.name}:{text.count(chr(10), 0, m.start()) + 1}')
    return out


def norm(s):
    return re.sub(r'[\s"]', '', s).lower()


def globals_of(path):
    depth, out = 0, {}
    for n, line in enumerate(text_of(path).split('\n'), 1):
        if depth == 0:
            m = ASSIGN.match(line)
            if m:
                out[norm(m.group(1))] = (m.group(1).strip(), m.group(2).strip(), f'{path.name}:{n}')
        depth = max(0, depth + line.count('{') - line.count('}'))
    return out


def functions(path):
    text, out = text_of(path), {}
    for m in FUNCTION.finditer(text):
        i = text.find('{', m.end())
        if i < 0:
            continue
        depth, j = 0, i
        while j < len(text):
            depth += {'{': 1, '}': -1}.get(text[j], 0)
            if depth == 0:
                break
            j += 1
        body = text[i:j + 1]
        out[m.group(1).lower()] = (m.group(1), re.sub(r'\s+', '', body).lower(),
                                   f'{path.name}:{text.count(chr(10), 0, m.start()) + 1}', body.count('\n') + 1)
    return out


def collect(parse, items):
    out = {}
    for p in scripts(items):
        out.update(parse(p))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('command', choices=('datablocks', 'globals', 'functions'))
    parser.add_argument('stock', help='folder (or file) of stock .cs scripts')
    parser.add_argument('mod', nargs='+', help='mod .cs files or folders')
    args = parser.parse_args()
    if args.command == 'datablocks':
        stock, mod = collect(datablocks, [args.stock]), collect(datablocks, args.mod)
        print('kind\tname\tfield\tstock\tmod\twhere')
        for key, (kind, name, fields, where) in mod.items():
            if key not in stock:
                print(f'{kind}\t{name}\t(new datablock)\t\t\t{where}')
                continue
            old = stock[key][2]
            for f in sorted(set(old) | set(fields)):
                a, b = old.get(f, '(unset)'), fields.get(f, '(unset)')
                if a.strip('"').lower() != b.strip('"').lower():
                    print(f'{kind}\t{name}\t{f}\t{a}\t{b}\t{where}')
        for key, (kind, name, _, where) in stock.items():
            if key not in mod:
                print(f'{kind}\t{name}\t(missing in mod)\t\t\t{where}')
    elif args.command == 'globals':
        stock, mod = collect(globals_of, [args.stock]), collect(globals_of, args.mod)
        rows = [('new', n, '', v, w) if k not in stock else ('changed', n, stock[k][1], v, w)
                for k, (n, v, w) in mod.items() if k not in stock or norm(stock[k][1]) != norm(v)]
        rows += [('stock-only', n, v, '', w) for k, (n, v, w) in stock.items() if k not in mod]
        print('status\tname\tstock\tmod\twhere')
        for r in sorted(rows):
            print('\t'.join(r))
    else:
        stock, mod = collect(functions, [args.stock]), collect(functions, args.mod)
        print('status\tname\tmod_where\tmod_lines\tstock_where')
        for k, (name, body, where, n) in sorted(mod.items()):
            s = stock.get(k)
            status = 'new' if s is None else 'same' if s[1] == body else 'changed'
            print(f'{status}\t{name}\t{where}\t{n}\t{s[2] if s else ""}')


if __name__ == '__main__':
    main()
