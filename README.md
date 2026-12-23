# Whorl

A Claude Code plugin that maps an app's logic loops as an interactive, zoomable map (System, Flow, Function, Loop, with where it all runs above them) and flags bad logic with deterministic rules. It surfaces issues and makes the code easier to understand; it never changes code or suggests fixes. An Auditor agent and a set of skills explain and triage what it finds.

Status: Phase 0. The plugin skeleton is in place (manifests, agents and skills as stubs, CI), and `engine/whorl validate` checks a map's two files. The viewer draws the sample map in `fixtures/shopfront/`, in the demo's styles for now. Nothing makes a map yet.

- [PRD.md](PRD.md): product requirements and the phased build plan (start here).
- [CLAUDE.md](CLAUDE.md): rules for Claude Code working in this repo.
- [CONTRIBUTING.md](CONTRIBUTING.md): checks, rules and changelog fragments.
- [prototype/whorl-demo-v4.html](prototype/whorl-demo-v4.html): the locked v4.28 prototype, the reference for how the viewer behaves. Its look comes from the Exocortex design system (PRD.md, "Look"). Open it in a browser. Do not edit it.
