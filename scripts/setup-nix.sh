#!/usr/bin/env bash
# Guided setup of Nix, direnv and nix-direnv for this repo. Run it with `make nix`.
# It asks before every change. It is safe to rerun, also after stopping halfway: each step looks at the
# machine's current state, and is skipped when it is already done.
# Written for bash 3.2, the version macOS ships.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

DETERMINATE_URL=https://install.determinate.systems/nix
UPSTREAM_URL=https://channels.nixos.org/nix-latest/nix-installer
TELEMETRY_VAR=DETSYS_IDS_TELEMETRY
# Not under /etc/systemd/system: the installer refuses to run when it finds a nix-daemon.service.d there.
LINUX_DROPIN=/usr/local/lib/systemd/system/nix-daemon.service.d/telemetry.conf
MAC_SERVICE=/Library/LaunchDaemons/systems.determinate.nix-daemon.plist
DIRENV_DIR=${DIRENV_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/direnv}
NIX_DIRENV_LIB=$DIRENV_DIR/lib/nix-direnv.sh
DIRENV_TOML=$DIRENV_DIR/direnv.toml
# direnv reads the older config.toml only when direnv.toml does not exist, so don't create one beside it.
if [ ! -e "$DIRENV_TOML" ] && [ -e "$DIRENV_DIR/config.toml" ]; then DIRENV_TOML=$DIRENV_DIR/config.toml; fi
# Some Nix versions still need these switched on; the flag is harmless on the others.
NIX=(nix --extra-experimental-features "nix-command flakes")

if [ -t 1 ]; then BOLD=$'\033[1m' RESET=$'\033[0m'; else BOLD='' RESET=''; fi

# Changing Determinate Nix's service needs root.
as_root() { if [ "$(id -u)" = 0 ]; then "$@"; else sudo "$@"; fi; }
step() { printf '\n%s%s%s\n\n' "$BOLD" "$*" "$RESET"; }
die() { printf '\n%s\n' "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

# confirm QUESTION: succeeds on yes, which is also what pressing Enter means.
confirm() {
  local reply
  while true; do
    read -r -p "$1 [Y/n] " reply || die "No answer, stopping."
    case $reply in
      '' | [Yy] | [Yy][Ee][Ss]) return 0 ;;
      [Nn] | [Nn][Oo]) return 1 ;;
    esac
  done
}

# Put Nix and the programs it installs on this script's PATH. A new terminal gets this from the
# shell files that the Nix installer edits.
load_nix() {
  local profile=/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
  if ! have nix && [ -r "$profile" ]; then
    set +u
    # shellcheck disable=SC1090
    . "$profile"
    set -u
  fi
  PATH=$PATH:$HOME/.nix-profile/bin:${XDG_STATE_HOME:-$HOME/.local/state}/nix/profile/bin
}

# The servers this machine's Nix downloads prebuilt packages from.
caches() {
  local list
  list=$("${NIX[@]}" config show substituters 2>/dev/null) || list=
  echo "${list:-https://cache.nixos.org/}"
}

# Print exactly what nix_add would install, and from where.
describe_package() {
  local version rev
  rev=$(grep -A 12 '"nixpkgs": {' flake.lock | sed -n 's/.*"rev": "\(.*\)".*/\1/p')
  if [ "$LISTED" = no ]; then
    echo "Reading the package list this repo pins, from https://github.com/NixOS/nixpkgs"
    LISTED=yes
  fi
  version=$("${NIX[@]}" eval --raw --inputs-from . "nixpkgs#$1.version" 2>/dev/null) ||
    die "Could not read the package list. Check your internet connection and rerun this."
  cat <<TEXT

This will install:
  What:   $1 $version ($2)
  From:   $(caches)
  Recipe: github.com/NixOS/nixpkgs, commit ${rev:0:12} (pinned in flake.lock)
  Where:  your own Nix profile. To remove it: nix profile remove $1

TEXT
}
LISTED=no

nix_add() {
  local verb=add
  "${NIX[@]}" profile add --help >/dev/null 2>&1 || verb=install # the name before Nix 2.30
  # --inputs-from takes the package from the nixpkgs version pinned in this repo's flake.lock.
  "${NIX[@]}" profile "$verb" --inputs-from . "nixpkgs#$1"
}

# ---------------- checks ----------------
check_system() {
  [ -t 0 ] || die "This setup asks questions, so run it in a terminal: make nix"
  case "$(uname -s).$(uname -m)" in
    Darwin.arm64 | Linux.x86_64 | Linux.aarch64) ;;
    Darwin.x86_64)
      die "This repo's Nix environment does not support Intel Macs: the package set it pins has dropped them." ;;
    *) die "This repo's Nix environment supports Apple Silicon Macs and 64-bit Linux (including WSL2), not $(uname -sm)." ;;
  esac
}

# ---------------- current state ----------------
# Where direnv's hook and the telemetry setting go. RC is empty for a shell this script does not know.
find_shell_rc() {
  SHELL_NAME=$(basename "${SHELL:-unknown}")
  case $SHELL_NAME in
    zsh) RC=${ZDOTDIR:-$HOME}/.zshrc ;;
    fish) RC=${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish ;;
    bash)
      RC=$HOME/.bashrc
      # Terminals on macOS open login shells, which read only the first of these files.
      if [ "$(uname -s)" = Darwin ]; then
        for RC in "$HOME/.bash_profile" "$HOME/.bash_login" "$HOME/.profile" "$HOME/.bash_profile"; do
          [ ! -e "$RC" ] || break
        done
      fi ;;
    *) RC='' ;;
  esac
}

is_determinate() { [[ $(nix --version 2>/dev/null) == *Determinate* ]]; }

# Two things report: the background service, and the commands you run. Each needs the setting.
service_telemetry_off() {
  if [ "$(uname -s)" = Darwin ]; then
    [ "$(/usr/libexec/PlistBuddy -c "Print :EnvironmentVariables:$TELEMETRY_VAR" "$MAC_SERVICE" 2>/dev/null)" = disabled ]
  else
    grep -qs "$TELEMETRY_VAR=disabled" "$LINUX_DROPIN" ||
      systemctl show nix-daemon.service -p Environment 2>/dev/null | grep -q "$TELEMETRY_VAR=disabled"
  fi
}
shell_telemetry_off() {
  [ "${DETSYS_IDS_TELEMETRY:-}" = disabled ] ||
    { [ -n "$RC" ] && grep -Eqs "^[^#]*${TELEMETRY_VAR}[= ]\"?disabled" "$RC"; }
}
telemetry_off() { service_telemetry_off && shell_telemetry_off; }

# The second pattern is the direnv plugin of Oh My Zsh.
hook_done() { [ -n "$RC" ] && grep -Eqs '^[^#]*(direnv hook|plugins=\(.*direnv)' "$RC"; }

nix_direnv_done() {
  local profile
  if [ -e "$NIX_DIRENV_LIB" ]; then
    # Our own file only helps while the package it loads is still installed.
    for profile in "$HOME/.nix-profile" "${XDG_STATE_HOME:-$HOME/.local/state}/nix/profile"; do
      [ ! -f "$profile/share/nix-direnv/direnvrc" ] || return 0
    done
  fi
  [ -e "$DIRENV_DIR/lib/hm-nix-direnv.sh" ] ||
    grep -qs nix-direnv "$DIRENV_DIR/direnvrc" "$HOME/.direnvrc" /etc/direnv/direnvrc
}

quiet_done() { grep -Eqs '^[[:space:]]*hide_env_diff[[:space:]]*=[[:space:]]*true' "$DIRENV_TOML"; }

trust_done() { have direnv && direnv status 2>/dev/null | grep -Eq '^Found RC allowed (0|true)$'; }

# nix-direnv saves the environment here, and rebuilds it when one of these files is newer.
load_done() {
  local saved
  for saved in .direnv/flake-profile-*.rc; do
    if [ "$saved" -nt flake.nix ] && [ "$saved" -nt flake.lock ] && [ "$saved" -nt .envrc ]; then return 0; fi
  done
  return 1
}

all_done=yes
report() { # report LABEL CHECK
  if "$2"; then printf '  [done]  %s\n' "$1"; else printf '  [to do] %s\n' "$1"; all_done=no; fi
}

show_state() {
  step "What is already set up"
  if have nix; then report "Nix: $(nix --version)" true; else report "Nix" false; fi
  if is_determinate; then report "Determinate's telemetry turned off (optional)" telemetry_off; fi
  if have direnv; then report "direnv: $(direnv version)" true; else report "direnv" false; fi
  report "direnv connected to your shell ($SHELL_NAME)" hook_done
  report "nix-direnv" nix_direnv_done
  report "direnv's long output turned off" quiet_done
  report "this repo trusted" trust_done
  report "environment built" load_done
}

# ---------------- Nix ----------------
install_nix() {
  local choice url name installer release
  # Either kind of Nix works here, so an existing one is kept.
  ! have nix || return 0
  step "Nix"
  cat <<'TEXT'
Nix is a package manager. This repo uses it to give everyone the same versions
of Octave, Dynare and Python, without touching the ones already on your system.
There are two versions to choose from. Both build this repo from the same
flake.lock, so you get the same packages either way.

  1) Determinate Nix
     A distribution of Nix made by a company, Determinate Systems. It follows
     upstream Nix and adds features such as parallel evaluation and lazy trees,
     which can make large projects faster to load. It treats flakes, the format
     this repo uses, as stable.
     Pick it for speed and extra features, and if you are happy to rely on a
     company's build of Nix.
     It sends usage data and crash reports to the company by default. If you
     pick it, the next question offers to turn that off.

  2) Upstream Nix
     The original, made by the NixOS community project. New features arrive
     later, and flakes are still labelled experimental, so its installer asks
     whether to enable them. Say yes.
     Pick it if you want the community's own release with no company involved.

The author of this repo prefers Determinate Nix, so it is the default.
Both can be removed later with: /nix/nix-installer uninstall

TEXT
  while true; do
    read -r -p "Which one? [1 = Determinate (default), 2 = upstream, q = quit] " choice || die "No answer, stopping."
    case $choice in
      '' | 1) name="Determinate Nix" url=$DETERMINATE_URL; break ;;
      2) name="upstream Nix" url=$UPSTREAM_URL; break ;;
      [Qq]) die "Stopped. Nothing was installed." ;;
    esac
  done

  # Both installers run Nix as a systemd service on Linux.
  if [ "$(uname -s)" = Linux ] && [ ! -d /run/systemd/system ] && [ -z "${NIX_INSTALLER_INIT:-}" ]; then
    die "Both installers need systemd, which is not running here.
On WSL2, turn it on and rerun this: https://learn.microsoft.com/windows/wsl/systemd"
  fi
  have curl || die "Please install curl first, then rerun this."
  if [ "$name" = "Determinate Nix" ]; then ask_telemetry; fi

  installer=$(mktemp) # in the system's temp folder, which cleans itself
  curl --proto '=https' --tlsv1.2 -fsSL "$url" -o "$installer" || die "Could not download $url"
  # The script at $url only downloads the real installer. This is the address it uses.
  release=$(sed -n 's/^NIX_INSTALLER_BINARY_ROOT=.*:-\(https:[^}]*\)}.*/\1/p' "$installer")
  cat <<TEXT

This will install:
  What:   $name${release:+, release ${release##*/}}
  From:   ${release:-$url}
          (through the install script at $url)
  Where:  /nix, plus a background service, build users, and settings in /etc

The installer now downloads itself, lists every change, and asks you to confirm
before it makes any. It needs your password, because /nix belongs to the system.

TEXT
  sh "$installer" install || die "Nix was not installed. Rerun this when you are ready."

  if [ "$TELEMETRY" = off ]; then keep_telemetry_off; fi

  load_nix
  have nix || die "Nix is installed. Open a new terminal and rerun this to continue."
  echo "Installed: $(nix --version)"
}

# ---------------- Determinate's telemetry ----------------
TELEMETRY=on

ask_telemetry() {
  step "Determinate's telemetry"
  cat <<'TEXT'
Determinate Nix reports to Determinate Systems by default: details of the
install, your system (such as its version, processor, memory, language and time
zone), which features are in use, and crash reports.
Turning it off covers the installer and the installed Nix. Features that
Determinate rolls out gradually may then stay off.
Details: https://docs.determinate.systems/guides/telemetry/

TEXT
  if ! confirm "Turn telemetry off?"; then
    echo "Leaving it on. Rerun \`make nix\` if you change your mind."
    return
  fi
  TELEMETRY=off
  export DETSYS_IDS_TELEMETRY=disabled NIX_INSTALLER_DIAGNOSTIC_ENDPOINT=""
  [ "$FRESH_NIX" = yes ] || return 0
  # The installer starts Nix's service itself, so give the service the setting before that.
  if [ "$(uname -s)" = Darwin ]; then
    as_root launchctl setenv "$TELEMETRY_VAR" disabled || true # lasts until a restart; see below
  else
    linux_service_telemetry_off
  fi
}

linux_service_telemetry_off() {
  # shellcheck disable=SC2016
  as_root mkdir -p "$(dirname "$LINUX_DROPIN")" &&
    printf '# Written by `make nix` in uruguay-inflation-dynamics.\n[Service]\nEnvironment=%s=disabled\n' "$TELEMETRY_VAR" |
    as_root tee "$LINUX_DROPIN" >/dev/null
}

mac_service_telemetry_off() {
  local try
  # Adding the dictionary fails when it exists, and deleting the entry fails when it doesn't. Both are fine.
  as_root /usr/libexec/PlistBuddy -c "Add :EnvironmentVariables dict" "$MAC_SERVICE" >/dev/null 2>&1 || true
  as_root /usr/libexec/PlistBuddy -c "Delete :EnvironmentVariables:$TELEMETRY_VAR" "$MAC_SERVICE" >/dev/null 2>&1 || true
  as_root /usr/libexec/PlistBuddy -c "Add :EnvironmentVariables:$TELEMETRY_VAR string disabled" "$MAC_SERVICE" || return 1
  as_root launchctl bootout system "$MAC_SERVICE" 2>/dev/null || true
  # Stopping takes a moment, and starting fails until it has finished.
  for try in 1 2 3 4 5 6 7 8 9 10; do
    if as_root launchctl bootstrap system "$MAC_SERVICE" 2>/dev/null; then return 0; fi
    sleep 1
  done
  echo "Nix's service did not restart after $try tries. Restart your Mac to start it."
}

# Make the choice last, for the service and for new terminals.
keep_telemetry_off() {
  local line="export $TELEMETRY_VAR=disabled"
  if ! service_telemetry_off; then
    if [ "$(uname -s)" = Darwin ]; then
      mac_service_telemetry_off
    else
      linux_service_telemetry_off &&
        { [ ! -d /run/systemd/system ] || { as_root systemctl daemon-reload && as_root systemctl try-restart nix-daemon.service; }; }
    fi || echo "Could not change Nix's service. Please set $TELEMETRY_VAR=disabled for it yourself."
  fi

  if [ "$SHELL_NAME" = fish ]; then line="set -gx $TELEMETRY_VAR disabled"; fi
  if [ -z "$RC" ]; then
    echo "Please set $TELEMETRY_VAR=disabled in your shell ($SHELL_NAME) yourself."
  elif ! grep -Eqs "^[^#]*${TELEMETRY_VAR}[= ]\"?disabled" "$RC"; then
    add_to_rc "Turn off Determinate Nix's telemetry" "$line"
  fi
  if telemetry_off; then echo "Telemetry is off for Nix's service and for new terminals."; fi
}

telemetry_step() {
  # A fresh install has already asked.
  if [ "$FRESH_NIX" = yes ] || ! is_determinate || telemetry_off; then return; fi
  ask_telemetry
  if [ "$TELEMETRY" = off ]; then keep_telemetry_off; fi
}

add_to_rc() { # add_to_rc COMMENT LINE
  mkdir -p "$(dirname "$RC")"
  if printf '\n# %s\n%s\n' "$1" "$2" >>"$RC"; then
    echo "Added to $RC: $2"
  else
    echo "Could not write to $RC. Please add this line yourself: $2"
  fi
}

# ---------------- direnv ----------------
install_direnv() {
  if have direnv && hook_done; then return; fi
  step "direnv"
  cat <<'TEXT'
direnv loads this repo's tools when you cd into the folder, and unloads them
when you leave. Without it, you would run `nix develop` each time.

TEXT
  if ! have direnv; then
    describe_package direnv https://direnv.net
    confirm "Install direnv?" || die "Stopped. You can still enter the environment with:
  nix --extra-experimental-features 'nix-command flakes' develop"
    nix_add direnv
  fi
  hook_done || hook_shell
}

# direnv only works once the shell calls it before each prompt.
hook_shell() {
  local line="eval \"\$(direnv hook $SHELL_NAME)\""
  if [ "$SHELL_NAME" = fish ]; then line='direnv hook fish | source'; fi
  if [ -z "$RC" ]; then
    echo "Your shell ($SHELL_NAME) needs direnv's hook added by hand: https://direnv.net/docs/hook.html"
    return
  fi
  echo "direnv needs one line at the end of $RC:"
  echo "  $line"
  if confirm "Add it?"; then
    add_to_rc "Load each project's environment on cd (https://direnv.net)" "$line"
  else
    echo "Skipped. direnv will not load anything until you add it."
  fi
}

# ---------------- nix-direnv ----------------
install_nix_direnv() {
  ! nix_direnv_done || return 0
  step "nix-direnv"
  cat <<'TEXT'
nix-direnv is an add-on that makes direnv remember the environment. After the
first load, cd is nearly instant, and Nix's cleanup won't delete the tools.

TEXT
  describe_package nix-direnv https://github.com/nix-community/nix-direnv
  echo "It is turned on by a small new file: $NIX_DIRENV_LIB"
  if confirm "Install nix-direnv?"; then
    nix_add nix-direnv
    mkdir -p "$DIRENV_DIR/lib"
    cat >"$NIX_DIRENV_LIB" <<'LIB'
# Use nix-direnv for `use flake` and `use nix`. Written by `make nix` in uruguay-inflation-dynamics.
for nix_direnv_rc in "$HOME/.nix-profile" "${XDG_STATE_HOME:-$HOME/.local/state}/nix/profile"; do
  nix_direnv_rc=$nix_direnv_rc/share/nix-direnv/direnvrc
  if [ -f "$nix_direnv_rc" ]; then
    source "$nix_direnv_rc"
    break
  fi
done
unset nix_direnv_rc
LIB
  else
    echo "Skipped. direnv still works, but it is slower to load."
  fi
}

# ---------------- quiet output ----------------
# The setting has to live in the user's direnv config: direnv does not let a repo control its own output.
quiet_direnv() {
  local toml=$DIRENV_TOML new
  ! quiet_done || return 0
  step "Quiet output"
  cat <<'TEXT'
On every cd, direnv prints the name of each variable it changes. For a Nix
environment that is a wall of text. The setting hide_env_diff turns it off for
all your projects, and keeps direnv's short status lines and errors.

TEXT
  direnv version 2.34.0 >/dev/null 2>&1 ||
    printf 'Your direnv is older than 2.34 and ignores this setting until you upgrade it.\n\n'
  if ! confirm "Set hide_env_diff = true in $toml?"; then
    echo "Skipped."
    return
  fi

  new=$(mktemp)
  if grep -Eqs '^[[:space:]]*hide_env_diff[[:space:]]*=' "$toml"; then
    sed -E 's/^([[:space:]]*hide_env_diff[[:space:]]*=).*/\1 true/' "$toml" >"$new"
  elif grep -Eqs '^[[:space:]]*\[global\]' "$toml"; then
    awk '{ print } !done && /^[[:space:]]*\[global\]/ { print "hide_env_diff = true"; done = 1 }' "$toml" >"$new"
  else
    if [ -s "$toml" ]; then { cat "$toml"; echo; } >"$new"; fi
    printf '[global]\nhide_env_diff = true\n' >>"$new"
  fi
  mkdir -p "$DIRENV_DIR"
  # Write through the file rather than replacing it, so a symlink into a dotfiles repo survives.
  if ! cat "$new" >"$toml"; then
    echo "Could not write to $toml. Please set hide_env_diff = true under [global] yourself."
  fi
  rm -f "$new"
}

# ---------------- trust the repo and build ----------------
trust_repo() {
  ! trust_done || return 0
  step "Trust this repo"
  cat <<TEXT
direnv runs a repo's .envrc file only after you approve it, because the file can
run any command. If the file changes later, direnv asks again.
This is all that is in $PWD/.envrc:

$(sed 's/^/    /' .envrc)

\`use flake\` loads the environment described in flake.nix, which you can read too.

TEXT
  if ! confirm "Trust this repo (direnv allow)?"; then
    echo "Skipped. Run \`direnv allow\` here when you are ready."
    return
  fi
  direnv allow .
}

# Print what the environment holds, read from flake.nix itself so that it cannot go out of date.
describe_environment() {
  local system shell tools total
  system=$(uname -m | sed 's/arm64/aarch64/')-$(uname -s | tr '[:upper:]' '[:lower:]')
  shell=.#devShells.$system.default
  echo "Working out what this needs..."
  tools=$("${NIX[@]}" eval --raw "$shell" --apply \
    'd: builtins.concatStringsSep "\n" (map (p: "  " + p.name) d.nativeBuildInputs)' 2>/dev/null) ||
    die "Could not read flake.nix's environment. Check your internet connection and rerun this."
  total=$("${NIX[@]}" build --dry-run "$shell" 2>&1) || die "$total"
  cat <<TEXT

This will install, in /nix only:
$tools

Compiled on your machine, from source:
  Dynare, from $(source_url "$system" dynare)
  SLICOT, a library Dynare needs, from $(source_url "$system" slicot)

Everything else is downloaded ready-made from:
  $(caches)
$(sed -n 's/.*will be fetched (\(.*\)):.*/  In total, with the libraries these need: \1/p' <<<"$total")

For the full list, run: nix build --dry-run $shell
Later, the first \`make\` command also downloads the Python packages listed in
uv.lock from https://pypi.org, into .venv in this folder.

TEXT
}
source_url() { "${NIX[@]}" eval --raw ".#packages.$1.$2.src.url" 2>/dev/null; }

load_environment() {
  if ! trust_done || load_done; then return; fi
  step "Build the environment"
  describe_environment
  echo "The first build takes a while."
  if confirm "Do it now?"; then
    # Check a variable that flake.nix sets: when the build fails, nix-direnv still exits with success.
    # shellcheck disable=SC2016
    env -u DYNARE_ROOT direnv exec . sh -c '[ -n "${DYNARE_ROOT:-}" ]' ||
      die "The environment did not load; the error is above. Rerun \`make nix\` to try again."
    echo
    echo "The environment works."
  else
    echo "Skipped. It will happen the next time you cd here."
  fi
}

check_system
load_nix
find_shell_rc
show_state
if [ "$all_done" = yes ]; then
  step "Everything is set up. Nothing to do."
  exit
fi

if have nix; then FRESH_NIX=no; else FRESH_NIX=yes; fi
install_nix
telemetry_step
install_direnv
install_nix_direnv
quiet_direnv
trust_repo
load_environment

step "Done"
echo "Open a new terminal and cd into $PWD."
echo "The tools load by themselves. README.md lists what you can run."
