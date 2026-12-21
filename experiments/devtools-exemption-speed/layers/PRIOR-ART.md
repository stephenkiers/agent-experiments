# Prior art

What others have measured or claimed about the first-run XProtect scan, checked against the source on
2026-12-20. Each quote below was copied from the page itself, not from a summary. The last column says
whether our probe reproduces it (see [RESULTS.md](RESULTS.md)). In our columns, **scanning** is the macOS
default and **not scanning** is the Developer Tools exemption.

| Source | Claim (verbatim) | Reproduced here? |
|---|---|---|
| Nicholas Nethercote, [Faster Rust builds on Mac](https://nnethercote.github.io/2025/09/04/faster-rust-builds-on-mac.html) (2025-09-04) | Build scripts "were much faster that way, e.g. 75ms vs. 300ms." | Partly. Same direction; our scan costs about 110 to 145 ms per new program, not about 225 ms. |
| Nethercote, same post | "Mads Marquart found that disabling XProtect reduced the runtime of this test suite from 9m42s to 3m33s" (the compiler's `tests/ui`, which "involves running almost 4,000 individual executables") | Not tried. We have no 4,000-executable suite; the probe's N = 1,000 is the nearest. |
| Nethercote, same post | "developers using other compiled languages will presumably benefit similarly" | Tested for C programs and C libraries (both scanned). Rust is the only language tested with a real suite. |
| Nethercote, quoting the Cargo PR | "the XprotectService daemon runs in a single thread, so if you try to launch 10 new binaries at once, the slowdown will be more than a second" | **Not reproduced** on macOS 27.3: 10 new programs at once took about 0.12 s wall when scanning, and 1,000 at once took 6.3 s against 135 s one at a time (about 20 scans in parallel). |
| Mads Marquart, [Cargo PR #15908](https://github.com/rust-lang/cargo/pull/15908) (open, not merged as of 2026-12-20) | `fn main() {}` on an M2: first launch "~180ms" with the scan, "~9ms" without (cold cache); "~120ms" vs "~3ms" warm; subsequent launches "~8ms" / "~4ms" | Yes, in shape: empty Rust program about 128 ms scanning vs about 3 ms not scanning; a second launch of the same program about 2 ms in both arms. |
| Same PR | "This is amplified if the binary links other libraries or frameworks" | Related: loading a new dylib is itself scanned (about 111 ms vs 0.7 ms). |
| [cargo-nextest macOS notes](https://nexte.st/docs/installation/macos/) | "A typical sign of this happening is even the simplest of tests in cargo nextest run taking more than 0.2 seconds." | Not reached. Our new test binaries took about 145 ms each when scanning, under the 0.2 s sign. On this Mac and macOS the sign would miss the scan. |
| nextest notes | "If you use a terminal multiplexer like tmux or zellij, you will need to add the multiplexer to Developer Tools. This is because exclusions apply to children of a process, and shells within the multiplexer are not children of the terminal." | Not exactly. Our not-scanning arm is a tmux server *started from* an exempt terminal; tmux itself is not listed. It stays exempt, so not scanning (new script about 5 ms). Only a tmux server started outside the terminal (by launchd) is scanned. |
| nextest notes | Homebrew's tmux and zellij are ad-hoc signed, so a listed multiplexer must be "re-add[ed] ... after each update" | Not tested. |
| nextest [issue #63](https://github.com/nextest-rs/nextest/issues/63) | Titled "Windows and macOS performance issues", open since 2022-02. | Background only. |
| Howard Oakley, Eclectic Light, [Checking code can take longer now](https://eclecticlight.co/2025/05/04/last-week-on-my-mac-checking-code-can-take-longer-now/) (2025-05-04) | "the XProtect scan completes first, returning its results to syspolicyd at 0.054 seconds after the start" (for an app being opened) | Not comparable: that is an app bundle opened from Finder, with the Gatekeeper and ticket checks too. |
| Oakley, [Can you disable Gatekeeper and XProtect?](https://eclecticlight.co/2026/08/06/can-you-disable-gatekeeper-and-xprotect/) (2026-08-06) | "In Tahoe, on-demand XProtect check against its detection rules may be omitted if the first three of those verify correctly." | Not tested; our programs are ad-hoc signed and not notarised, so they would not qualify. |
| [Chaperone](https://github.com/dedalozzo/chaperone) README and its [MacPorts port PR](https://github.com/macports/macports-ports/pull/36460) | "every freshly built binary is scanned by XProtect on its first launch, which can take seconds or even minutes" | **Not reproduced.** Every new program here cost about 0.1 to 0.15 s. We did not see seconds per program, at loads up to about 5. |
| Chaperone README | Multiplexer sessions "run under a daemon launched by `launchd`, so the daemon is the responsible process, not the terminal app you see." Only an app that LaunchServices starts "becomes a fresh responsible process." | Consistent with what we see: the tmux server inherits the exemption of whatever started it. Our scanning arm uses exactly this (a tmux server started by launchd). |
| Chaperone README | After adding the app, "a fresh probe's first launch takes about 10 ms (measured here: 0.010–0.013 s)" | Close: 2.5 to 5 ms here for a first launch when not scanning. |

## Not found

- **The "slicer" claim** named in the plan for this work could not be traced to a source. It is left out
  rather than paraphrased.
- The "single thread" sentence was not found in Nethercote's own words; he quotes it from the Cargo PR,
  and it is attributed to the PR above.

## Also seen, not checked

- An Alacritty issue ([#8785](https://github.com/alacritty/alacritty/issues/8785)) reports Alacritty
  listed in Developer Tools but still slow on macOS 26.2, while Terminal.app and iTerm2 were fast.
