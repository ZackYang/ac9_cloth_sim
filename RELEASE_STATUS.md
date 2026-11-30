# 0.5.0 release preparation

## Published state and subsequent maintenance

Version [0.5.0](https://github.com/openfashion-labs/ac9_cloth_sim/releases/tag/v0.5.0)
and [Runtime 1.0.0](https://github.com/openfashion-labs/ac9_cloth_sim/releases/tag/runtime-1.0.0)
were published as previews on 2026-11-30. The tested source was `5b49ac7`, CI run
`46375166950`; the published tags point to `6968afb`, whose file tree matches that source.
The persistent catalog and [site deployment](https://github.com/openfashion-labs/ac9_cloth_sim/actions/runs/46384508869)
completed. All three public ZIPs were retrieved anonymously and matched the tested sizes and SHA256 values.

The maintainer recorded isolated Blender 5.2.1 checks with those public downloads:
split installation enabled both components; main reinstallation retained the runtime files;
the published all-in-one 0.4.0 ZIP updated to 0.5.0. Each installed main's 508 Python files
matched its public ZIP. An excessively long profile failed while installing 0.4.0 and was
preserved as failed; the update passed in a fresh short profile. These are installation checks,
not additional cloth-quality or GPU simulation certification.

Completion metadata now records `ready=true`, with no remaining publication checks for the
already published 0.5.0. Asset authorization is unchanged. This maintenance branch repairs
tooling and procedures; it does not replace immutable 0.5.0 assets. Exact-source approval,
current-main tree and existing-tag guards still apply.

The Actions approval lookup failure, bounded waiting for new Release state, preflight, UTF-8
and restart handling are addressed by this change. The separate NVIDIA/GPL assessment-table
follow-up remains outstanding; no new license permission is claimed.

## Historical preparation record (superseded by the published state above)

This candidate repairs the split-distribution work omitted from 0.4.0.
It also includes the completed feature fixes and UI/UX updates for 0.5.0.
The distribution changes are reviewed in PR #13; this dependent feature PR is reviewed separately.
Both PRs are intended for one 0.5.0 release. A standalone 0.4.1 release is not planned.
Completed settings, shape restoration and diagnosis images are included in Japanese and English. Further image work was deferred by the maintainer and is outside this review scope.
It is a draft, not a published split release. Version 0.4.0 remains available as an all-in-one ZIP.

| Requirement | Candidate status |
|---|---|
| Restore distribution CPU checks and generation of full/main/runtime artifacts | Restored in this candidate; CI results are attached to the PR |
| Reject a workflow missing the split-distribution requirements | Independent release-scope CI and omission regression tests added |
| Public repository index, Release assets and installation URL | Publication/catalog/site code connected and rehearsed offline; actual activation and public HTTPS checks remain pending |
| Main-component third-party notices | Corrected the conflicting bundled-wheel introduction; component credits preserved |
| Separate runtime distribution terms | [Clause-by-clause maintainer assessment](tools/RUNTIME_DISTRIBUTION_ASSESSMENT.md), including the Blender shared-wheel limitation, is recorded for the pinned wheels and retained notices. Asset authorization is prepared; final approval must cover this source head. |
| Installation and update through the public URL in Blender | Pending; local package validation is insufficient |

Asset authorization is enabled in this preparation candidate's `.github/release_scope.json`.
Publication is not complete: `ready` remains false, and public-URL installation/update verification remains pending.
The tag workflow only builds and checks packages. Actual publication still requires successful CI and approval
of the final source, a matching merged main tree, the required tags and explicit execution of `publish-distribution`.

The branch README can be viewed before merging. The documentation workflow builds PRs,
but currently deploys the public site only from main; there is no hosted documentation PR preview.

A loopback candidate repository/page is being tested separately from public publishing.
The current Windows UI automation tool rejected the cross-window browser-to-Blender drag
before delivering it. This is not a passed drag-and-drop test. Testing the same URL with
Blender's standard installation operator is a separate, limited check.

The maintainer subsequently confirmed successful drag-and-drop main installation
from the local candidate on 2026-11-25. This is separate from AI URL/operator checks
and does not prove installation/update from the future public HTTPS repository.

See [publishing instructions](tools/PUBLISHING.md) for immutable asset promotion,
the persistent catalog branch, whole-site deployment and required approval.
Publication completion remains false. Enabling asset authorization alone does not run or complete publication.
