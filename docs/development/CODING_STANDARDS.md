# Coding standards

Most code here belongs to someone else's code base. **Match the file you are in.**

| Area | Style |
|---|---|
| `src/game` | Tabs, braces on their own line, spaces inside parentheses, Hungarian member names (`m_flNextAttack`). C++14 at most; no exceptions or STL in game classes |
| Engine patches | Upstream style of each file. Mark project changes that are not obvious with a `gc` or `GC_NAME` comment |
| `scripts/*.py` | Python 3 standard library only. Print ASCII only: consoles here use a legacy code page and `python -I` ignores `PYTHONIOENCODING` |
| `scripts/*.ps1` | Must run in Windows PowerShell 5.1. ASCII only |
| Markdown | English, relative links, checked by `scripts/check_docs.py` |

## Rules

- No whole-file reformatting. `src/game` must stay comparable with the decompilation, and patches must stay small. For this reason there is no
  `.clang-format`.
- Keep line endings: `src/game` is stored byte for byte (mostly CRLF). `.gitattributes` handles the rest.
- Do not rename decompiled identifiers in a commit that also changes behaviour.
- Comments explain why. For a fix, say what went wrong.
- Pointers never go into `int` or `long`: [rules](../porting/64BIT_PORTING.md#rules-for-new-code).
- No machine-specific paths in tracked files; use `config.local.ps1`.
