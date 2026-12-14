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

function set_prompt {
    PS1=''

    if [[ -n "${VIRTUAL_ENV_PROMPT}" ]]; then
        PS1+=$'%F{yellow}(${VIRTUAL_ENV_PROMPT})%f'
    elif [[ -n "${CONDA_DEFAULT_ENV}" ]]; then
        PS1+=$'%F{green}(${CONDA_DEFAULT_ENV})%f'
    fi

    PS1+='%(?.%F{white}.%F{red})%#%f '

    RPS1=''
    if [[ -n "${__CONTAINER_NAME}" ]]; then
        RPS1+=" %B%F{green}[  ${__CONTAINER_NAME//\%/%%} ]%f%b"
    fi
}

function __prompt_precmd {
    local pre_prompt

    set_prompt
    vcs_info

    pre_prompt=$'\n'
    pre_prompt+=$'%B%F{blue}%~%f%b${vcs_info_msg_0_}%F{yellow}%(1j. %j󰜎 .)%f'
    print -rP "${pre_prompt}"
}

add-zsh-hook precmd __prompt_precmd
# <<< prompt <<<
