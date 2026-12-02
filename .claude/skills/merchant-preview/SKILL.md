---
name: merchant-preview
description: Build and publish the Open Enrichment merchant change page - a private Artifact that lists each new or changed merchant with its icon, transaction examples and changed fields. Use in the openenrichment.org repository whenever the user asks for a "preview page", "preview", "show changes", "what's changed" or a review of merchant data changes, and offer or make it after a batch of merchants.csv or merchant-icons edits or a commit of them. In this repository it replaces /change-preview for merchant data changes.
---

# Merchant preview

This repository has one kind of preview page for merchant data: a list of merchant records with icons, published as a private Artifact. Do not use `/change-preview` (before/after screenshots and diff sections) for merchant data changes. Use it only if the change is to app code and the user asks for that kind of page.

`build.py` and `template.html` in this folder make the page. Do not write the page by hand, and do not restyle it. If the layout must change, change `template.html` so that all later pages stay the same.

## 1. Choose what to compare

`build.py` compares a git ref with the working tree. Uncommitted and untracked files are always included.

- **Uncommitted work** (the usual case): `--base HEAD`, which is the default.
- **Right after a commit, tree clean**: `--base HEAD~1` for that commit, or `--base main` for the whole branch.
- **The user names a commit or branch**: use that as the base.

If the default finds no changes, try the next option before you tell the user there is nothing to show.

## 2. Build

Run the script from the repository root. Write the output to a new folder in the scratchpad, one folder per page, and not into the repository.

```
python3 .claude/skills/merchant-preview/build.py <scratchpad>/merchant-preview-<n>/page --base <ref>
```

The script prints the count of new, changed and removed merchants, and the names of merchants with no icon. It writes:

- `page/index.html`: the page, with the data inline.
- `page/icons/<region>/<file>`: a copy of each icon the page shows. A location row with no icon of its own shows the icon of its parent.
- `page/icons.json`: the list of icon paths to publish.

## 3. Publish

Publish with the Artifact tool. If this session has not published an Artifact yet, call the Artifact tool with `action: "quickstart"`, `intent: "other"` first.

- `file_path`: `page/index.html`
- `root`: the `page` folder
- `files`: the array from `page/icons.json`
- `icon`: `receipt`
- `description`: one sentence that says what the changes are, for example "Location rows for Priceline and a new Sushi Naya icon."
- `label`: the base, for example "Working tree after f30be1a"

Each request for a page is a new Artifact, so use a new output folder each time. Publish the same folder again only to correct the page you just made.

## 4. Report

Give the link, what the page compares, the counts, and the merchants that have no icon. Say that the page is private until the user shares it. Do not paste the merchant list into the chat.

## Notes

- The page is a snapshot. Make a new one after more edits.
- The page tests each transaction example against the pattern of its row and flags "No match". A location row with examples and no pattern (the pattern is on the parent only, as for Hijinx Hotel) shows no flag, because there is no pattern to test.
- The statement line tester on the page tests only the new and changed merchants.
- `build.py` reads the repository in the current directory. Use `--repo PATH` to read a different checkout.
