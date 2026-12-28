# Update channel contract

Repository: `CLoos2332/FlipStation`

The updater consumes the latest non-draft, non-prerelease GitHub Release. A valid release requires:
1. Tag `vX.Y.Z`.
2. Asset `FlipStation_vX.Y.Z_Windows.zip`.
3. Asset `FlipStation_vX.Y.Z_Windows.zip.sha256`.
4. SHA-256 sidecar whose first whitespace-separated token is the 64-character archive digest.
5. Archive layout with one top-level `FlipStation/` directory and a package version matching the release tag.

Do not publish a release until the ZIP and checksum have been generated from the exact same tested build. The initial v0.6.1 Windows archive still needs to be attached to the first GitHub Release before in-app update checks can succeed.
