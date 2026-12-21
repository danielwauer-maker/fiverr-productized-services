# C.5.4 corrective increment

Windows QA of 9d2cb72: 122 discovered, 112 passed, 8 errors, 2 skipped. The new state path was passed to lstat before existence was established. Handle FileNotFoundError only in commercial read and first-write paths; existing link/reparse checks elsewhere remain unchanged. Five integration regressions cover missing state, first save, review/edit, unresolved assessment, and invalid state paths/content. Existing approval remains independent. QA pending. Browser acceptance pending.
