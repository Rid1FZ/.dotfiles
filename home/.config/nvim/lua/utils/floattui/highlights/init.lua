---@class FloatTUIHighlights
local M = {}

local colors = require("utils.floattui.highlights.colors")
local highlight = require("utils").highlight

local api = vim.api

---Setup all floattui highlight groups
---@return nil
M.setup_highlights = function()
    -- Dimmed layer rendered behind the floating window
    highlight("FloatTUIBackdrop", { bg = colors.backdrop })
end

---Setup highlight groups and keep them alive across `:colorscheme` changes
---@return nil
M.setup = function()
    M.setup_highlights()

    api.nvim_create_autocmd("ColorScheme", {
        group = api.nvim_create_augroup("FloatTUIHighlights", { clear = true }),
        callback = M.setup_highlights,
    })
end

return M
