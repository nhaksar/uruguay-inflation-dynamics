#!/usr/bin/env bash
# Guided setup of Nix, direnv and nix-direnv for this repo. Run it with `make nix`.
# It asks before every change, and it is safe to rerun: steps that are already done are skipped.
# Written for bash 3.2, the version macOS ships.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

DETERMINATE_URL=https://install.determinate.systems/nix
UPSTREAM_URL=https://channels.nixos.org/nix-latest/nix-installer
DIRENV_DIR=${DIRENV_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/direnv}
# Some Nix versions still need these switched on; the flag is harmless on the others.
NIX=(nix --extra-experimental-features "nix-command flakes")

if [ -t 1 ]; then BOLD=$'\033[1m' RESET=$'\033[0m'; else BOLD='' RESET=''; fi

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

# ---------------- 1. Nix ----------------
install_nix() {
  local choice url name installer
  step "Step 1 of 5: Nix"
  if have nix; then
    echo "Already installed: $(nix --version). Keeping it; either kind of Nix works here."
    return
  fi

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
     Its installer sends diagnostics to the company by default. To turn that
     off, stop here and run: NIX_INSTALLER_DIAGNOSTIC_ENDPOINT="" make nix

  2) Upstream Nix
     The original, made by the NixOS community project. New features arrive
     later, and flakes are still labelled experimental, although its installer
     switches them on.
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

  echo
  echo "Next, the $name installer lists what it will change, then asks you to confirm."
  echo "It needs your password, because Nix lives in /nix."
  echo "Installer: $url"
  installer=$(mktemp) # in the system's temp folder, which cleans itself
  curl --proto '=https' --tlsv1.2 -fsSL "$url" -o "$installer" || die "Could not download $url"
  sh "$installer" install || die "Nix was not installed. Rerun this when you are ready."

  load_nix
  have nix || die "Nix is installed. Open a new terminal and rerun this to continue."
  echo "Installed: $(nix --version)"
}

# ---------------- 2. direnv ----------------
install_direnv() {
  step "Step 2 of 5: direnv"
  cat <<'TEXT'
direnv loads this repo's tools when you cd into the folder, and unloads them
when you leave. Without it, you would run `nix develop` each time.

TEXT
  if have direnv; then
    echo "Already installed: direnv $(direnv version)."
  elif confirm "Install direnv with Nix?"; then
    nix_add direnv
  else
    die "Stopped. You can still enter the environment with:
  nix --extra-experimental-features 'nix-command flakes' develop"
  fi
  hook_shell
}

# direnv only works once the shell calls it before each prompt.
hook_shell() {
  local shell rc line
  shell=$(basename "${SHELL:-unknown}")
  # shellcheck disable=SC2016
  case $shell in
    zsh) rc=${ZDOTDIR:-$HOME}/.zshrc line='eval "$(direnv hook zsh)"' ;;
    fish) rc=${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish line='direnv hook fish | source' ;;
    bash)
      rc=$HOME/.bashrc line='eval "$(direnv hook bash)"'
      # Terminals on macOS open login shells, which read only the first of these files.
      if [ "$(uname -s)" = Darwin ]; then
        for rc in "$HOME/.bash_profile" "$HOME/.bash_login" "$HOME/.profile" "$HOME/.bash_profile"; do
          [ ! -e "$rc" ] || break
        done
      fi ;;
    *)
      echo "Your shell ($shell) needs direnv's hook added by hand: https://direnv.net/docs/hook.html"
      return ;;
  esac

  # The second pattern is the direnv plugin of Oh My Zsh.
  if [ -f "$rc" ] && grep -Eq '^[^#]*(direnv hook|plugins=\(.*direnv)' "$rc"; then
    echo "Your shell already loads direnv ($rc)."
    return
  fi
  echo "direnv needs one line at the end of $rc:"
  echo "  $line"
  if confirm "Add it?"; then
    mkdir -p "$(dirname "$rc")"
    printf '\n# Load each project'\''s environment on cd (https://direnv.net)\n%s\n' "$line" >>"$rc" ||
      echo "Could not write to $rc. Please add the line yourself."
  else
    echo "Skipped. direnv will not load anything until you add it."
  fi
}

# ---------------- 3. nix-direnv ----------------
install_nix_direnv() {
  local lib=$DIRENV_DIR/lib/nix-direnv.sh
  step "Step 3 of 5: nix-direnv"
  cat <<'TEXT'
nix-direnv is an add-on that makes direnv remember the environment. After the
first load, cd is nearly instant, and Nix's cleanup won't delete the tools.

TEXT
  if grep -rqs nix-direnv "$DIRENV_DIR/direnvrc" "$DIRENV_DIR/lib" "$HOME/.direnvrc" /etc/direnv ||
    [ -e "$DIRENV_DIR/lib/hm-nix-direnv.sh" ]; then
    echo "Already set up."
  elif confirm "Install nix-direnv with Nix, and turn it on in $lib?"; then
    nix_add nix-direnv
    mkdir -p "$DIRENV_DIR/lib"
    cat >"$lib" <<'LIB'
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

# ---------------- 4. quiet output ----------------
# The setting has to live in the user's direnv config: direnv does not let a repo control its own output.
quiet_direnv() {
  local toml=$DIRENV_DIR/direnv.toml new
  # direnv reads the older config.toml only when direnv.toml does not exist, so don't create one beside it.
  if [ ! -e "$toml" ] && [ -e "$DIRENV_DIR/config.toml" ]; then toml=$DIRENV_DIR/config.toml; fi

  step "Step 4 of 5: quiet output"
  cat <<'TEXT'
On every cd, direnv prints the name of each variable it changes. For a Nix
environment that is a wall of text. The setting hide_env_diff turns it off for
all your projects, and keeps direnv's short status lines and errors.

TEXT
  direnv version 2.34.0 >/dev/null 2>&1 ||
    printf 'Your direnv is older than 2.34 and ignores this setting until you upgrade it.\n\n'
  if grep -Eqs '^[[:space:]]*hide_env_diff[[:space:]]*=[[:space:]]*true' "$toml"; then
    echo "Already quiet."
    return
  fi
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

# ---------------- 5. trust the repo ----------------
trust_repo() {
  step "Step 5 of 5: trust this repo"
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

  echo
  echo "The first load downloads Octave and Python and builds Dynare, which takes a while."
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
install_nix
install_direnv
install_nix_direnv
quiet_direnv
trust_repo

step "Done"
echo "Open a new terminal and cd into $PWD."
echo "The tools load by themselves. README.md lists what you can run."
