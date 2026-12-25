local M = {}

local directions = {
    h = { edge = "left", tmux = "NvimTmuxNavigateLeft" },
    j = { edge = "bottom", tmux = "NvimTmuxNavigateDown" },
    k = { edge = "top", tmux = "NvimTmuxNavigateUp" },
    l = { edge = "right", tmux = "NvimTmuxNavigateRight" },
}

local is_kitty = (vim.env.KITTY_WINDOW_ID or "") ~= "" or vim.env.TERM == "xterm-kitty"
local is_nested_nvim = (vim.env.NVIM or "") ~= ""
local is_tmux = (vim.env.TMUX or "") ~= ""

---Whether this Neovim should report itself to Kitty
M.enabled = is_kitty and not is_nested_nvim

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
---@param value? string nil removes the variable
function M.set_user_var(name, value)
    if not M.enabled or not has_tty_ui() then
        return
    end

    local payload = value ~= nil and (name .. "=" .. vim.base64.encode(value)) or name
    vim.api.nvim_ui_send("\027]1337;SetUserVar=" .. payload .. "\007")
end

---Move to the split in the direction of key, then on into tmux or Kitty
---@param key "h"|"j"|"k"|"l"
function M.navigate(key)
    local direction = directions[key]
    local use_kitty = M.enabled and not is_tmux

    -- 2 means the command exists. The plugin creates it shortly after startup
    if not use_kitty and vim.fn.exists(":" .. direction.tmux) == 2 then
        vim.cmd[direction.tmux]()
        return
    end

    local before = vim.api.nvim_get_current_win()
    -- wincmd raises an error in the command-line window
    if not pcall(vim.cmd.wincmd, key) then
        return
    end

    if use_kitty and vim.api.nvim_get_current_win() == before then
        M.set_user_var("KITTY_NAV", direction.edge)
    end
end

return M
