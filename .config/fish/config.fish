fish_add_path --path ~/.local/bin

if status is-interactive
    # Shell integration
    if command -q starship
        # Once a command runs, its prompt collapses to this: the blank line the full prompt also
        # starts with (add_newline), the prompt's margin rule in the theme's darkest ANSI colour,
        # and the status-coloured character.
        function starship_transient_prompt_func
            echo
            set_color black
            echo -n ▎
            set_color normal
            starship module character $argv
        end
        starship init fish | source
        enable_transience
    end
    command -q direnv; and direnv hook fish | source
    command -q zoxide; and zoxide init fish --cmd cd | source

    # Minimal fuzzy finder
    set -gx FZF_DEFAULT_OPTS '--style=minimal --height=40% --layout=reverse --info=inline-right --prompt="❯ " --pointer="❯" --marker="•" --color=base16,bg:-1,gutter:-1,border:0,separator:0,prompt:2,pointer:5,hl:5,hl+:13'
    if command -q fd
        set -gx FZF_DEFAULT_COMMAND 'fd --type f --strip-cwd-prefix --hidden --follow --exclude .git'
        set -gx FZF_CTRL_T_COMMAND "$FZF_DEFAULT_COMMAND"
        set -gx FZF_ALT_C_COMMAND 'fd --type d --strip-cwd-prefix --hidden --follow --exclude .git'
    end
    command -q bat; and set -gx FZF_CTRL_T_OPTS '--preview "bat --color=always --theme=ansi --style=numbers --line-range=:100 {}" --preview-window="right,55%,border-left"'
    command -q eza; and set -gx FZF_ALT_C_OPTS '--preview "eza --tree --level=2 --icons=auto --color=always {}" --preview-window="right,55%,border-left"'
    command -q fzf; and fzf --fish | FZF_CTRL_R_COMMAND= source

    # History
    command -q atuin; and atuin init fish | source

    # File listing
    # Names are clickable links (OSC 8) on a terminal only, so pipes and (ls) stay plain text.
    # eza's own --hyperlink=auto does not recognise Ghostty (eza 0.23.5).
    if command -q eza
        function ls --wraps eza --description 'eza, one entry per line'
            set -l link
            isatty stdout; and set link --hyperlink=always
            eza --icons=auto --group-directories-first -1 $link $argv
        end
    end

    # Git
    abbr lg 'lazygit'
    abbr gd 'git diff'
    abbr ga 'git add .'
    abbr gc 'git commit -am'
    abbr gl 'git log'
    abbr gs 'git status'
    abbr gst 'git stash'
    abbr gsp 'git stash pop'
    abbr gp 'git push'
    abbr gpl 'git pull'
    abbr gsw 'git switch'
    abbr gsm 'git switch main'
    abbr gb 'git branch'
    abbr gbd 'git branch -d'
    abbr gco 'git checkout'
    abbr gsh 'git show'

    # Navigation
    abbr l 'ls'
    abbr ll 'ls -l'
    abbr la 'ls -a'
    abbr lla 'ls -la'
end
