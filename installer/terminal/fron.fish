# Fron §11. This file is sourced from the user's fish/conf.d directory.
status is-interactive; or return
set -q __fron_interactive; and return
set -g __fron_interactive 1

set -g fish_color_command cyan
set -g fish_color_param normal
set -g fish_color_error red
set -g fish_color_autosuggestion brblack
set -g fish_pager_color_completion cyan
set -g fish_pager_color_description yellow
set -g fish_autosuggestion_enabled 1

if not type -q fll
    alias fll 'eza --long --group-directories-first --git'
end
if not type -q fcat
    alias fcat 'bat --paging=never'
end
if not type -q fgs
    alias fgs 'git status --short --branch'
end
if not type -q fgl
    alias fgl 'git log --oneline --decorate --graph'
end
if not type -q fgit
    function fgit --description 'Git with delta'
        command git -c core.pager=delta -c interactive.diffFilter='delta --color-only' $argv
    end
    complete -c fgit -w git
end

# Keep Fish history local. Do not execute the selected line.
if not type -q fhist
    function fhist --description 'Search local Fish history'
        if set -q fish_private_mode
            return 1
        end
        if set -q fish_history; and test -z "$fish_history"
            return 1
        end
        builtin history search --null -- $argv | fzf --read0 --no-multi
    end
end

if not set -q fish_private_mode
    if command -sq zoxide; and not type -q fz
        zoxide init --cmd fz fish | source
    end
end

if command -sq starship
    if not set -q STARSHIP_CONFIG; and not test -f "$__fish_config_dir/../starship.toml"
        set -gx STARSHIP_CONFIG "$__fish_config_dir/fron/starship.toml"
    end
    starship init fish | source
end
