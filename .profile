# User binaries for the graphical session (greetd sources this) and bash login shells.
export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"

# Build acceleration for every build in the session: terminals, agents and GUI-launched tools.
# Projects that own their toolchain (ash&oat's native build) strip these. Cargo's compiler cache
# and build directory are in ~/.cargo/config.toml.
#
# Every sccache client reads its config, which sets where compiles run, through its own
# XDG_CONFIG_HOME. Pinning the config keeps a build under a sandboxed XDG environment (test
# harnesses) on the same settings as every other build. sccache.service owns the server.
export SCCACHE_CONF="$HOME/.config/sccache/config"
export CC=clang CXX=clang++
export CMAKE_C_COMPILER_LAUNCHER=sccache CMAKE_CXX_COMPILER_LAUNCHER=sccache
# One linker for C, C++ and Rust; without it C and C++ link with GNU ld. On Crabling's test
# binaries (30 Oct 2026, interleaved rebuilds) mold was about 10-15% faster than rustc's default
# rust-lld, and wild was no faster than mold overall.
linker=mold
export LDFLAGS="-fuse-ld=$linker"
export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=clang
export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS="-Clink-arg=-fuse-ld=$linker -Clink-arg=-Wl,-plugin,/usr/lib/LLVMgold.so"
unset linker


# Added by Antigravity CLI installer
export PATH="/home/ren/.local/bin:$PATH"
