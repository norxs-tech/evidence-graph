# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The version numbers
follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

- Badge of the OpenSSF Best Practices program in the README.

## [0.1.2] - 2026-12-28

This release replaces all earlier ones.

- Items and links in TOML with kinds that the project defines.
- Check of links and evidence, output as text and SARIF 2.1.0.
- Acceptance of results in the JUnit XML format, single cases or groups.
- Impact analysis for files, Git revisions and third-party packages.
- Traceability matrix as Markdown, CSV and Mermaid.
- Tests on Linux, Windows and macOS with every supported version of Python. The tests of the release
  run on its source archive, on x86_64 and aarch64.
- Source archive, SPDX bill of materials, results of the tests, SHA-256 checksums, and signed
  attestations of the origin and of the tests.

## Earlier versions

Versions before 0.1.2 are withdrawn: on Windows they can stop when an output contains characters
that are not in its code page.
