### Added

- **A stub for `pr-diagram`.** It will add a picture to a pull request description when the change is hard to follow in
  words.

### Changed

- **Whorl surfaces issues and does not fix them.** The Fixer agent, `/whorl:fix` and the `fixer_model` setting are gone.
  Whorl never edits code or suggests a change; a finding can be copied to Quorum.
- **The build plan is now version 1.3.** The first release is the full map, redrawn with each commit, with a timeline of
  earlier commits and production data over it as heat. The same commit always gives the same map. The viewer takes its
  look from the Exocortex design system and its behaviour from the v4.28 prototype. A Platform phase, which reads
  Terraform and similar files, follows the first release. The stubs point to their new steps.
- **`baseline` and `review-pr` are set aside.** Their stubs stay and say so.
