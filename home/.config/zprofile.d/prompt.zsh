#!/bin/env zsh

# >>> prompt >>>
typeset -g VIRTUAL_ENV_DISABLE_PROMPT=1
setopt prompt_subst transient_rprompt nopromptbang prompt{cr,percent,sp,subst}

autoload -Uz vcs_info add-zsh-hook add-zle-hook-widget
zstyle ':vcs_info:*' enable git svn
zstyle ':vcs_info:*' check-for-changes true
zstyle ':vcs_info:*' unstagedstr '*'
zstyle ':vcs_info:*' stagedstr '+'
zstyle ':vcs_info:git*' formats " %F{magenta}%b%u%c%f"

# Resolve container name once at shell startup (Distrobox, Toolbox, Podman, Docker)
typeset -g __CONTAINER_NAME=''
() {
    if [[ -n "${CONTAINER_ID}" ]]; then
        __CONTAINER_NAME="${CONTAINER_ID}"
    elif [[ -r /run/.containerenv ]]; then
        local line
        while IFS= read -r line; do
            if [[ "${line}" == name=* ]]; then
                __CONTAINER_NAME="${${${line#name=}//\"/}//\'/}"
                break
            fi
        done < /run/.containerenv
    fi

    if [[ -z "${__CONTAINER_NAME}" && ( -n "${container}" || -f /.dockerenv ) ]]; then
        __CONTAINER_NAME="${(%):-%m}"
    fi
}

function __prompt_precmd {
    vcs_info

    local top_line=$'%B%F{blue}%~%f%b${vcs_info_msg_0_}%F{yellow}%(1j. %j󰜎 .)%f'
    local bottom_line=''

    if [[ -n "${VIRTUAL_ENV_PROMPT}" ]]; then
        bottom_line+=$'%F{yellow}(${VIRTUAL_ENV_PROMPT})%f'
    elif [[ -n "${CONDA_DEFAULT_ENV}" ]]; then
        bottom_line+=$'%F{green}(${CONDA_DEFAULT_ENV})%f'
    fi
    bottom_line+='%(?.%F{white}.%F{red})%#%f '

    PS1=$'\n'"${top_line}"$'\n'"${bottom_line}"

    if [[ -n "${__CONTAINER_NAME}" ]]; then
        RPS1="%F{green}[  ${__CONTAINER_NAME//\%/%%} ]%f"
    else
        RPS1=''
    fi
}

function __prompt_transient {
    PS1='%(?.%F{white}.%F{red})%#%f '
    RPS1=''
    zle .reset-prompt
}

add-zle-hook-widget zle-line-finish __prompt_transient

function TRAPINT {
    if zle && [[ "${CONTEXT}" == start ]]; then
        __prompt_transient
    fi
    return $(( 128 + $1 ))
}

add-zsh-hook precmd __prompt_precmd
# <<< prompt <<<
