#!/bin/env zsh

# >>> prompt >>>
typeset -g VIRTUAL_ENV_DISABLE_PROMPT=1
setopt prompt_subst nopromptbang prompt{cr,percent,sp,subst}
autoload -Uz vcs_info add-zsh-hook
zstyle ':vcs_info:*' enable git svn
zstyle ':vcs_info:*' check-for-changes true
zstyle ':vcs_info:*' unstagedstr '*'
zstyle ':vcs_info:*' stagedstr '+'
zstyle ':vcs_info:git*' formats " %F{magenta}%b%u%c%f"

# Resolve container name once at shell startup (Distrobox, Toolbox, Podman, Docker)
typeset -g __CONTAINER_NAME=''
if [[ -n "${CONTAINER_ID}" ]]; then
    __CONTAINER_NAME="${CONTAINER_ID}"
elif [[ -r /run/.containerenv ]]; then
    local __line
    while IFS= read -r __line; do
        if [[ "${__line}" == name=* ]]; then
            __CONTAINER_NAME="${${${__line#name=}//\"/}//\'/}"
            break
        fi
    done < /run/.containerenv
    unset __line
elif [[ -n "${container}" || -f /.dockerenv ]]; then
    __CONTAINER_NAME="${(%):-%m}"
fi

function __prompt_precmd {
    setopt local_options extended_glob
    vcs_info

    local left_raw="%B%F{blue}%~%f%b${vcs_info_msg_0_}%F{yellow}%(1j. %j󰜎 .)%f"
    local right_raw=''

    if [[ -n "${__CONTAINER_NAME}" ]]; then
        right_raw="%F{green}[  ${__CONTAINER_NAME//\%/%%} ]%f"
    fi

    # Strip ANSI escape codes to measure exact visible column width
    local left_plain="${${(%)left_raw}//$'\e'\[[0-9;]#m/}"
    local right_plain="${${(%)right_raw}//$'\e'\[[0-9;]#m/}"
    local pad=$(( COLUMNS - ${(m)#left_plain} - ${(m)#right_plain} ))

    local top_line="${left_raw}"
    if [[ -n "${right_raw}" ]] && (( pad >= 2 )); then
        top_line+="${(l:${pad}:: :)}${right_raw}"
    fi

    local bottom_line=''
    if [[ -n "${VIRTUAL_ENV_PROMPT}" ]]; then
        bottom_line+="%F{yellow}(${VIRTUAL_ENV_PROMPT//\%/%%})%f"
    elif [[ -n "${CONDA_DEFAULT_ENV}" ]]; then
        bottom_line+="%F{green}(${CONDA_DEFAULT_ENV//\%/%%})%f"
    fi
    bottom_line+='%(?.%F{white}.%F{red})%#%f '

    PS1=$'\n'"${top_line}"$'\n'"${bottom_line}"
    RPS1=''
}

function __prompt_transient {
    PS1='%(?.%F{white}.%F{red})%#%f '
    RPS1=''
    zle .reset-prompt
}

zle -N zle-line-finish __prompt_transient

function TRAPINT {
    if zle; then
        __prompt_transient
    fi
    return $(( 128 + $1 ))
}

add-zsh-hook precmd __prompt_precmd
# <<< prompt <<<
