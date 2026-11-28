---@class FloatTUI
local M = {}

---@class TUIInstance
---@field buf integer Buffer number
---@field win integer Window number

---@type table<string, TUIInstance>
local tuis = {}

---Tracks every floating window opened by this module (mapped to its backdrop window) so the
---single, module-level VimResized handler can resize all of them without accumulating
---duplicate autocmds.
---@type table<integer, integer>
local float_wins = {}

---Backdrop opacity: 0 is fully opaque, 100 is fully transparent.
local BACKDROP_BLEND = 60
local BACKDROP_ZINDEX = 44
local POPUP_ZINDEX = 45

local floor = math.floor
local o = vim.o
local bo = vim.bo -- always use the index form: bo[something]
local wo = vim.wo -- always use the index form: wo[something]
local api = vim.api
local cmd = vim.cmd

require("utils.floattui.highlights").setup()

---Get window configuration for floating window
---@return vim.api.keyset.win_config
local get_win_config = function()
    local columns = o.columns
    local lines = o.lines
    local cmdheight = o.cmdheight

    local width = floor(columns * 0.9)
    local height = floor(lines * 0.8)
    local col = floor((columns - width) / 2)
    local row = floor((lines - (cmdheight + 2 + height)) / 2)

    return {
        relative = "editor",
        width = width,
        height = height,
        col = col,
        row = row,
        style = "minimal", -- No borders or extra UI elements
        border = "rounded",
        zindex = POPUP_ZINDEX,
    }
end

---Get window configuration for the backdrop covering the whole editor
---@return vim.api.keyset.win_config
local get_backdrop_config = function()
    return {
        relative = "editor",
        width = o.columns,
        height = o.lines,
        col = 0,
        row = 0,
        style = "minimal",
        focusable = false,
        border = "none",
        zindex = BACKDROP_ZINDEX,
    }
end

---Close the backdrop that belongs to a floating window.
---Safe to call more than once for the same window.
---@param win integer Popup window number
---@return nil
local close_backdrop = function(win)
    local backdrop = float_wins[win]
    float_wins[win] = nil

    if backdrop and api.nvim_win_is_valid(backdrop) then
        api.nvim_win_close(backdrop, true)
    end
end

-- Single module-level WinClosed handler
-- NOTE: Neovim does not fire WinClosed for a window closed from inside a TermClose handler,
-- so `set_autocommands` calls `close_backdrop` itself for that path.
api.nvim_create_autocmd("WinClosed", {
    group = api.nvim_create_augroup("FloatTUIBackdropClose", { clear = true }),
    callback = function(args) close_backdrop(tonumber(args.match) --[[@as integer]]) end,
})

-- Single module-level VimResized handler
api.nvim_create_autocmd("VimResized", {
    group = api.nvim_create_augroup("FloatTUIResize", { clear = true }),
    callback = function()
        for win, backdrop in pairs(float_wins) do
            if api.nvim_win_is_valid(win) then
                api.nvim_win_set_config(win, get_win_config())
                if api.nvim_win_is_valid(backdrop) then
                    api.nvim_win_set_config(backdrop, get_backdrop_config())
                end
            else
                -- Prune stale entries so the table stays small.
                close_backdrop(win)
            end
        end
    end,
})

---Create a floating window
---@param opts? {buf?: integer}
---@return TUIInstance
local create_floating_window = function(opts)
    opts = opts or {}

    -- Create a buffer
    local buf = nil
    if api.nvim_buf_is_valid(opts.buf) then
        buf = opts.buf
    else
        buf = api.nvim_create_buf(false, true) -- No file, scratch buffer
    end

    -- Create the backdrop (below the popup). It never takes focus.
    local backdrop_buf = api.nvim_create_buf(false, true)
    bo[backdrop_buf].bufhidden = "wipe"
    local backdrop = api.nvim_open_win(backdrop_buf, false, get_backdrop_config())
    wo[backdrop].winhighlight = "Normal:FloatTUIBackdrop"
    wo[backdrop].winblend = BACKDROP_BLEND

    -- Create the floating window
    local win = api.nvim_open_win(buf --[[@as integer]], true, get_win_config())

    -- Register the new window so the module-level resize handler can find it.
    float_wins[win] = backdrop

    return { buf = buf, win = win }
end

---Set autocommands for terminal buffer.
---
---Only a TermClose handler is registered here.  The VimResized handler is
---intentionally kept at module level (see above) so it is registered exactly
---once regardless of how many terminals are opened.
---
---Each TermClose handler gets its own uniquely-named augroup so that
---re-opening the same buffer always replaces the old handler rather than
---stacking a second one on top.
---@param buf integer Buffer number
---@param win integer Window number
---@return nil
local set_autocommands = function(buf, win)
    -- Use a buffer-specific group name so re-opening the same buffer clears
    -- any handler registered during a previous open.
    local close_group = api.nvim_create_augroup("FloatTUIClose_" .. buf, { clear = true })

    api.nvim_create_autocmd("TermClose", {
        buf = buf,
        group = close_group,
        callback = function()
            -- Close the backdrop and remove the window from the tracking table before
            -- closing the window so the VimResized handler never tries to resize a dying window.
            -- WinClosed is not fired for windows closed from inside TermClose, so this has to
            -- be done explicitly here.
            close_backdrop(win)

            if api.nvim_win_is_valid(win) then
                api.nvim_win_close(win, true)
            end

            pcall(vim.api.nvim_buf_delete, buf, { force = true })
        end,
    })
end

---Open a TUI application in a floating window
---@param command string The command to run
---@return TUIInstance
M.open = function(command)
    if tuis[command] == nil then
        tuis[command] = {
            buf = -1,
            win = -1,
        }
    end

    if not api.nvim_win_is_valid(tuis[command].win) then
        tuis[command] = create_floating_window({ buf = tuis[command].buf })
        if bo[tuis[command].buf].buftype ~= "terminal" then
            cmd.terminal(command)
        end
        set_autocommands(tuis[command].buf, tuis[command].win)
        cmd.startinsert()
    end

    return tuis[command]
end

return M
