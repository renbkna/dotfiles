# Select each project’s .node-version; use system Node outside projects. Quiet: switching
# versions on cd prints nothing.
/usr/bin/fnm env --use-on-cd --version-file-strategy recursive --log-level quiet --shell fish | source
