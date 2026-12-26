---
name: pr-diagram
description: Draw the part of a change that is hard to follow in a diff, as a PNG for the pull request description. Use while writing or updating a PR description when the change touches a loop, a request's path, what a status can change to, how services connect, or deploy files such as Terraform.
argument-hint: "[PR]"
---

# /whorl:pr-diagram

Give a pull request the one picture that explains it, or none. The request: `$ARGUMENTS`

A script decides what is worth a picture and draws it from the map of both commits. You write only its title and the line above each
half. Never draw a diagram of your own in its place, and never change a box, a wire or a number.

1. **Commit first.** The picture compares commits, so what isn't committed isn't in it. The base is the branch that the pull request
   goes into: fetch it and use `origin/<base>`.

2. **Ask what changed** with the whorl MCP tool `draw`, giving only `compare`. If it says that there is no map or nothing to compare,
   write the description without a picture. Say so only when the user asked for one.

3. **What would be lost comes first.** When lines start with "Say this first", put those sentences at the very top of the
   description, as they are, and tell the user about them too.

4. **Choose at most one picture,** from the list under "Worth a picture". Take the one that the pull request is about, which is mostly
   the first. If nothing is listed there, there is no picture: words will do. A user who asks for a picture of something else gets it.

5. **Draw it:** `draw` again with its id as `target`, `form: png`, and in plain words:
   - `title`: what the change does, such as "Stop charging after five tries".
   - `before` and `after`: what each half shows, such as "Tries again for ever" and "Gives up after five tries". Leave them out to keep
     what the script says.

   Say only what the picture or the diff shows. The first line of the answer is the file, and the last is its alt text.

   **For a fix of something slow or broken,** also give `proof`, which adds three columns below the picture:
   - `private`: true only when `gh repo view --json visibility -q .visibility` says `PRIVATE` or `INTERNAL`. Then Whorl adds what
     production shows. Never write production's numbers anywhere else in the description of a public repo.
   - `checked`: what you ran in this session on the code before and after, and what came out. If you ran nothing, leave it out.
   - `expected`: your estimate, and what it follows from. Leave it out when you have no grounds for one.

6. **Put it in the description,** right after the summary, between two marks that let you find it again:

   ```markdown
   <!-- whorl:picture lp-73d65c05db086cd4 -->
   ![the alt text](/full/path/to/the/file.png)
   <!-- /whorl:picture -->
   ```

   Then let the GitHub CLI upload the file and put its address there, when you make or edit the pull request:

   ```bash
   gh pr edit <number> --body-file <body.md> --attach <file.png>
   ```

   `gh pr create` takes the same two options. In the alt text, write `(` and `)` for square brackets. Never commit the picture.

7. **If the upload isn't possible,** ask `draw` again with `form: mermaid`, put the block and the lines below it, all but the last, between the marks instead of the image, and
   tell the user why. That is so when `gh` is older than 2.99.0 and doesn't know `--attach`, when it isn't signed in with an account
   that can write to the repo, and on GitHub Enterprise Server. If you can't edit the pull request at all, give the user the file.

8. **When the branch changes later,** and the description has the marks, do steps 2 to 7 again. Replace what is between the
   marks, and leave the rest of the description as it is. Take the picture out when the change isn't worth one any more.

Tell the user in one line which picture the description has and why, as the list says it. Whorl shows a change. It doesn't judge
it or suggest another one, so don't add advice to the picture.
