local is_kitty = (vim.env.KITTY_WINDOW_ID or "") ~= "" or vim.env.TERM == "xterm-kitty"
local is_nested_nvim = (vim.env.NVIM or "") ~= ""

if is_kitty and not is_nested_nvim then
    local OSC_SET_USER_VAR = "\027]1337;SetUserVar="
    local BEL = "\007"
    local USER_VAR_NAME = "IS_NVIM"
    local USER_VAR_ENABLED = "1"

    ---@return boolean
    local function has_tty_ui()
        for _, ui in ipairs(vim.api.nvim_list_uis()) do
            if ui.stdout_tty then
                return true
            end
        end
        return false
    end

    ---@param name string
    ---@param value? string
    local function set_kitty_user_var(name, value)
        if not has_tty_ui() then
            return
        end

        local payload = value ~= nil and (name .. "=" .. vim.base64.encode(value)) or name
        vim.api.nvim_ui_send(OSC_SET_USER_VAR .. payload .. BEL)
    end

    local kitty_group = vim.api.nvim_create_augroup("KittyIsNvim", { clear = true })

    vim.api.nvim_create_autocmd({ "UIEnter", "VimResume" }, {
        group = kitty_group,
        desc = "Set Kitty IS_NVIM user variable",
        callback = function() set_kitty_user_var(USER_VAR_NAME, USER_VAR_ENABLED) end,
    })

    vim.api.nvim_create_autocmd({ "VimLeave", "VimSuspend" }, {
        group = kitty_group,
        desc = "Unset Kitty IS_NVIM user variable",
        callback = function() set_kitty_user_var(USER_VAR_NAME, nil) end,
    })

    -- Handle manual :source or lazy loading after UIEnter has already fired
    if has_tty_ui() then
        set_kitty_user_var(USER_VAR_NAME, USER_VAR_ENABLED)
    end
end
