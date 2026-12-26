# How it works

```text
leak_check.py      starts the program
leakcheck/
  cli.py           reads the command and prints the result
  scanner.py       chooses what to scan and collects findings
  git.py           runs Git and reads its diffs
  rules.py         decides whether a line contains a secret
  hook.py          turns the pre-commit hook on or off
```

All three scans end in the same function, `find_secrets(line, path)`. Only the source of the lines is different: files, staged changes or old commits.

## Two kinds of rule

**Known formats.** Some keys have a fixed shape. A Google API key starts with `AIza` and has 39 characters. These rules give few false alarms.

**Suspicious names.** Most passwords have no shape, so the tool looks at the name beside the value, as in `password = "..."`.

- In code, only a quoted value counts. `password = getPassword()` is fine.
- In config files, quotes are optional, because `spring.datasource.password=...` is normal there.
- Placeholders such as `changeme` and `${DB_PASSWORD}` are skipped.
- A `secret` or `token` value must also look random.

## What "looks random" means

The tool measures **Shannon entropy**: how unpredictable the characters are, in bits per character. `aaaa` scores 0 and `abcd` scores 2. The tool asks for at least 16 characters and a score of 3 or more.

It is a rough test. A long sentence without spaces can pass, so this rule also needs a suspicious name.

## Reading the history

`git log --all -p` shows the lines each commit added. The tool reads them oldest first, so it reports the commit where a secret first appeared.

The reader counts lines using each `@@` header. It cannot just look for `+++` to find file names, because an added line can start with those characters too.

Options such as `--no-ext-diff` and `--src-prefix=a/` are always set, so personal Git settings cannot change the format and hide a secret.

## Safety decisions

| Decision | Reason |
|---|---|
| Secrets are masked everywhere | Terminal output is often copied into chats and build logs |
| Finding IDs do not include a hash of the secret | A weak password could be guessed from its hash |
| The hook uses full paths | It must not run a file with the same name from the repo being checked |
| Another tool's hook is never replaced or removed | It may be doing something important |
| An empty scan is an error, not "clean" | A wrong path should not look like good news |
| Skipped files are listed by `scan` | You should know what was not checked |

## Speed

A minified file can be one line of several megabytes. The first version compared each match with all earlier matches, which became slow when a line had thousands. It now marks used characters in a `bytearray` instead, and a test covers this case.
