# Reference: Linux flock(2) open-file-description and inode lifecycle

- Title: flock(2) — Linux manual page
- URL: https://man7.org/linux/man-pages/man2/flock.2.html
- Accessed: 2026-12-14

## Relevant documented behavior (paraphrased)

- flock applies a lock to the open file referred to by the supplied descriptor.
- Locks are associated with an open file description.
- Descriptors duplicated by dup() or inherited by fork() refer to the same lock.
- The lock is released by LOCK_UN on a duplicate descriptor or after all descriptors referring to that open file description are closed.
- Separate open() calls for the same file are treated independently by flock().

## Project experiment boundary

The sidecar unlink, atomic replacement, directory rename and copy/unlink migration outcomes are validated by the repository's Linux test model. The report does not attribute those exact rename/unlink outcomes to a guarantee explicitly specified by the flock(2) manual; it records inode identity and observed lock conflicts in the tested environment.

## Source
This record summarizes the flock(2) description and is not a verbatim reproduction of the man page.
