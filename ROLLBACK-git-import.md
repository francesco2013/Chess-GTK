# Rollback — git import of the Chess App (v1.3.0)

This document records exactly what changed when the Chess App was turned into a
git repository, and how to undo all of it.

## What changed

1. The project tree was moved (same filesystem, no copy) to allow a
   `src/` layout:

   - **was:** `/workspace/chess-gtk`
   - **now:** `/workspace/src/chess-gtk`
   - a **relative symlink** was left at the old path:
     `/workspace/chess-gtk -> src/chess-gtk`
     so every script, launcher, shortcut and deploy step that still uses
     `/workspace/chess-gtk` keeps working unchanged.

2. `git init` was run inside `/workspace/src/chess-gtk`, on branch `master`,
   with a single commit: **`Import Chess App v1.3.0`**.
   A `.gitignore` was added (dist/, *.deb, *.tar.gz, build output, `__pycache__/`,
   `*.pyc`, virtualenvs, caches, logs, local state).

3. `tools/test_no_gicairo.sh` had its hard-coded `cd /workspace/chess-gtk`
   replaced with a path-relative `cd` (works from any location).

4. Nothing was pushed anywhere, no remote was added, no GitHub repository was
   created, and the deploy pipeline was not modified.

## Backup taken before the move

```
~/hermes-config-backups/chess-gtk-pre-git-20261104-213344.tar.gz
```

Contents: the complete pre-git tree (including `dist/`, `__pycache__/`, preview
shots). Restore with:

```bash
mkdir -p /tmp/restore && tar xzf ~/hermes-config-backups/chess-gtk-pre-git-20261104-213344.tar.gz -C /tmp/restore
```

## Full rollback to the pre-git state

```bash
# 1. remove the repo entirely
rm -rf /workspace/src/chess-gtk          # this deletes .git as well

# 2. put the tree back where it was
tar xzf ~/hermes-config-backups/chess-gtk-pre-git-20261104-213344.tar.gz -C /workspace
#    -> recreates /workspace/chess-gtk

# 3. drop the now-dangling convenience symlink at the old path
rm -f /workspace/chess-gtk               # only if step 2 was not used
```

Note: after step 2 the old directory path is a real directory again, so the
symlink from step 3 no longer applies — only delete it if the tarball was *not*
restored there.

## Rollback of only the git part (keep the new location)

```bash
rm -rf /workspace/src/chess-gtk/.git /workspace/src/chess-gtk/.gitignore \
       /workspace/src/chess-gtk/ROLLBACK-git-import.md
```

The symlink `/workspace/chess-gtk -> src/chess-gtk` can stay; it is harmless.

## Verification performed after the import

- Full Python test suite ran from the *old* symlinked path
  (`cd /workspace/chess-gtk && ./run_tests.sh`) → `ALL SUITES PASSED`.
- `readlink -f /workspace/chess-gtk` → `/workspace/src/chess-gtk`.
