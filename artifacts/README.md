# artifacts

Archives built from source by `packaging/<name>/build.sh`, staged at
`artifacts/<name>/<name>-<arch>.tar.gz`. In GitHub Actions the `ghostty` job
builds them and passes them to the `build` job. Locally, run the build script
yourself before `podman build`.

`build_files/build.sh` installs the archives a profile lists in its
`packages-source.txt`; the archive contents are extracted over `/`.
