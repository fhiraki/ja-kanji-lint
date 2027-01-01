# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A CLI that detects and fixes Chinese (simplified/traditional) kanji misused in Japanese text. All code is in `ja_kanji_lint.py`, which must stay a single file using only the Python 3.11+ standard library. There is no build step, linter config, or package manifest. `README.md` is the user-facing reference for options and detection categories, with English first and Japanese second. Update both halves when behavior changes. User-facing messages and code comments are in Japanese.

## Commands

```bash
# Run the test suite (all cases live in selftest(); exits 0 on pass, 1 on failure)
python3 ja_kanji_lint.py --selftest

# Report on the sample fixtures (exit 1 is expected because they contain errors)
python3 ja_kanji_lint.py testdata

# Preview fixes without writing
python3 ja_kanji_lint.py testdata --diff

# Exercise one function (-B avoids leaving __pycache__ in the repo)
python3 -B -c "import ja_kanji_lint as f; print(f.scan_text('关门と手机'))"
```

`selftest()` cannot run individual cases. To check one behavior, call the function directly as above.

- Scanning `.` from the repo root reports the README and fixtures, which contain Chinese characters on purpose. In a directory walk, `iter_files` skips the script itself, `DEFAULT_EXCLUDES`, and Git-ignored paths.
- Do not run `--fix` on `testdata/`. The fixtures contain errors on purpose, so copy them elsewhere first.

## Architecture

`main()` runs a linear pipeline: `iter_files` → `FileScanner.classify` → `FileScanner.scan` → report → `print_diff` / `apply_fix`.

**Git integration.** `git_ignored_paths` calls `git ls-files` once per repository, and `_is_entirely_ignored` calls it once more for a directory passed directly that has ignored files. Scanned repositories are untrusted, so every call must go through `_run_git`, which sets `core.fsmonitor=false`, because that setting can run arbitrary commands. `_git_env` also forbids lazy fetches and every transport, because a partial-clone configuration can run commands through its remote URL. It starts Git by the absolute path from `_find_git`, because Windows looks for a bare `git` (and `shutil.which` does too) in the current directory first. It also clears `GIT_*` variables so the tool works inside Git hooks. Paths are compared through `_path_key` because macOS Git returns NFC names while the filesystem can return NFD.

**Directory walk.** `iter_files` yields only regular files. It does not follow symbolic links, which could lead `--fix` outside the tree, or open FIFOs, which would block. Directories that cannot be listed go to `unreadable` and make the exit status 2.

**Scan regions.** `scan` computes per-line column spans, and all detection and fixing happens only inside them. Documents use whole lines. Code uses `iter_comment_spans` after `mask_strings` blanks strings that span lines, unless `--include-strings` selects whole lines. `mask_strings` first runs `mask_tokens` for the extensions in `TOKEN_RULES`, which removes what line-based quote matching misreads: character literals, raw strings, `` `…` `` names in SQL, operators such as `-->` in Haskell. It then uses `mask_shell` (quotes and here-documents) for shell files and `yaml_parts` for YAML block scalars, quoted strings that span lines, and flow collections. `mask_php_html` blanks HTML outside PHP tags, and the whole file when there is no tag but it looks like HTML. `_line_block_end` keeps quotes inside Ruby `=begin`…`=end` from starting a string. For other languages it uses `mask_heredocs` (Ruby and PHP) and then `mask_multiline_strings` (the `MULTILINE_STRINGS` table, JavaScript regex literals, and strings with embedded expressions). The `INTERPOLATIONS` table describes those strings per language, and `_interpolated_end` finds where one ends, because the expression can contain the same quote, as in `"${d["key"]}"`. For Ruby it also reads `%` literals and regexes, and `_ruby_literal_at` tells them from modulo and division by what comes before. When it finds no end, the older line-based rules apply, and the range it already read is not tried again, which keeps long lines linear. A masker must keep column positions, and a string that never closes must not hide the rest of the file. `SYNTAX` holds per-language rules for where `#` starts a comment (never at `#{` in Ruby, which is almost always inside a string) and which quotes ignore backslashes, and its `apostrophe` field says whether `'` starts a string (it does not in Rust, Haskell, and Lisp). `word_quotes` ignores a quote right after a word (`don't`), `continued` carries a line comment past a trailing `\`, and `line_end` ends one early (`?>` in PHP); every marker check goes through `_is_comment_start`. An `EXT_LANG` entry can have a third element for markers that count only at the start of a line, such as `;` in INI files. A block comment marked `nested` counts inner openers, but `_check_nesting` turns that off when the comment never closes, so a stray `/*` cannot make the rest of the file a comment. SQL is not marked, because nesting depends on the dialect. With `--l10n`, translation files use `locale_value_spans`, which excludes keys, including several on one line. `classify` checks `DOC_EXTS` before `EXT_LANG`, so an extension in both (`.tex`) or added through `--ext` is scanned as a whole document, even a code extension like `.py`. `SAME_FORMAT` maps variants such as `.mdx` and `.jsonc` to the extension whose document rules apply, and `scan` passes that format on. `declared_chinese_spans` drops the parts that a file itself declares as Chinese, in documents too (JSON `zh` keys, HTML `lang`). It ignores tags inside the Markdown code ranges that `protected_spans` collects in `code`. `protected_spans` removes URLs, code in documents (`_doc_code_spans` for formats other than Markdown), Markdown link targets and front matter keys such as `slug`, HTML attributes such as `href` and `id`, `<style>` and `<script>`, link targets in other markup (`_FILE_REF_RES`), JSON keys, and JSON values that refer to keys or files from fixing, but they are still reported. `_md_anchor_spans` keeps in-page links and their headings in step: either both are fixed or neither is. It also leaves headings alone when the fix would merge the names of two headings and a link points to one of them. A link that matches no known heading also blocks headings with the same letters. `_url_spans` ends a URL before kana, unless more path follows or the URL is quoted. `placeholder_spans` does the same for variable names and tag attributes in JSON and translation files. It works on one whole translation at a time, because a placeholder can span lines, and it must leave the text inside ICU branches fixable.

**Detection and fixing are separate code paths.** The `scan_*` functions produce findings, while `fix_region` produces the rewritten text. A new rule usually needs:
- a change on both sides, with any flag gating both equally (see how `--no-typos` and `--width` are handled), and `--ignore-chars` checked on both through `_has_ignored`;
- an entry in `KIND_LABEL`, because `print_report` raises `KeyError` on an unknown kind.

`apply_spans` takes every position from the original line, because a fix can change the text length and would otherwise shift later spans.

Lines can be megabytes long (minified JSON), so per-line code and regexes must stay linear. Use possessive repeats (`++`, `*+`) where a nested repeat can fail. Do not restart a match from inside a string, and do not rebuild the line once per span.

**Character tables.**
- `_MAP_SRC` builds `MAP`, the auto-fixed one-to-one pairs.
- `_REVIEW_SRC` and the literal entries form `AMBIGUOUS`, which is report-only, for characters with several candidates or valid Japanese uses (names, old forms).
- `_CHINESE_WORDS` and `_JAPANESE_WORDS` narrow `AMBIGUOUS` by context in `is_ambiguous_use`. Common Japanese kanji such as 机 and 据, and old forms common in names such as 澤 and 國, are reported only inside listed Chinese words. Do not list words that can also be names, such as 光榮 or 廣義. Japanese words are checked first, so 回数据え置き is not read as 数据 and 若干部分 is not read as 干部.
- `SUSPICIOUS` is report-only, for Chinese function characters. Japanese words that use one, such as 哪吒 and 喇嘛, go in `_JAPANESE_WORDS`.
- `is_simplified_only` also reports characters that are in GB2312 but in neither JIS X 0208/0213 nor Big5.

Never use "not encodable in Shift-JIS" alone as evidence that a character is not Japanese. Real names such as 森鷗外 and 草彅剛 fail that test, and many Taiwanese characters are valid Japanese. Import fails on malformed tokens, self-mappings, conflicting mappings, overlap between `MAP` and the report-only tables, or a `MAP` key that is in cp932 or in both the JIS and Big5 sets.

**Output and exit codes.** Exit status is 2 for errors, 1 for findings in the `--fail-on` kinds (all kinds by default), and 0 otherwise. It is computed before fixes are applied, so a successful `--fix` still returns 1. A failed write during `--fix` raises it to 2 and the remaining files are still fixed. A binary or undecodable file is an error only when its extension is a known one, not when `--all` picked it up. Files with a Chinese name are skipped before they are read, so their encoding does not matter. With `--json`, stdout must contain only valid JSON, so diffs and backup notices go to stderr, and `_dump_json` escapes characters the output encoding cannot represent.

**File writes.** `apply_fix` writes through a temp file and `os.replace`, preserving permissions, BOMs, UTF-16/32 byte order, and line endings. `encode_like` also keeps the original bytes of characters that cp932 encodes in two ways, such as ∵ and 髙. `_create_backup` creates each backup with `O_EXCL` and a new number, so it never overwrites an earlier backup or writes through a symbolic link. A file with hard links is rewritten in place by `_overwrite_in_place`, with a temp copy of the original to restore from, so that the links stay intact, and `main` fixes it once even when several of its names are scanned. It refuses to write when the file no longer matches what was scanned. Keep these guarantees when changing it. `main` skips `*.bak-ja-kanji-lint` in every mode so backups are never rewritten, and it processes each real path once so a second pass cannot overwrite a backup with fixed content.

**Global state.** `--ext` and `--words` mutate the module-level `DOC_EXTS` and `TYPO_WORDS`, so repeated `main()` calls in one process share those changes.
