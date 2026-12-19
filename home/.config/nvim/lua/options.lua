---@diagnostic disable: assign-type-mismatch, param-type-mismatch
---@class Options
local M = {}

local filetype = vim.filetype
local opt = vim.opt
local g = vim.g
local env = vim.env
local fn = vim.fn
local cmd = vim.cmd

---Setup options for neovim
---@return nil
M.setup = function()
    --------------------------------------------------------------------
    -- Global variables
    --------------------------------------------------------------------
    g.mapleader = " "
    g.tex_flavor = "latex"
    g.health = { style = "float" }

    --------------------------------------------------------------------
    -- Neovide specific variables
    --------------------------------------------------------------------
    if vim.g.neovide then
        g.neovide_cursor_animation_length = 0
        g.neovide_scroll_animation_length = 0
        g.neovide_progress_bar_enabled = false
        g.neovide_hide_mouse_when_typing = true
        g.neovide_floating_blur_amount_x = 2.0
        g.neovide_floating_blur_amount_y = 2.0
    end

    --------------------------------------------------------------------
    -- Disable unused built-in plugins
    --------------------------------------------------------------------
    g.loaded_gzip = 1
    g.loaded_nvim_zip_plugin = 1
    g.loaded_tar = 1
    g.loaded_tarPlugin = 1
    g.loaded_netrw = 1
    g.loaded_netrwPlugin = 1
    g.loaded_matchit = 1
    g.loaded_spellfile_plugin = 1
    g.loaded_tutor = 1
    g.loaded_remote_plugins = 1

    --------------------------------------------------------------------
    -- Disable unused providers
    --------------------------------------------------------------------
    g.loaded_python3_provider = 0
    g.loaded_ruby_provider = 0
    g.loaded_perl_provider = 0
    g.loaded_node_provider = 0

    --------------------------------------------------------------------
    -- Performance optimizations
    --------------------------------------------------------------------
    opt.backup = false
    opt.writebackup = false

    --------------------------------------------------------------------
    -- General options
    --------------------------------------------------------------------
    opt.winborder = "rounded"
    opt.title = true
    opt.laststatus = 3
    opt.showtabline = 0
    opt.showmode = false
    opt.clipboard = "unnamedplus"
    opt.cursorline = true
    opt.termguicolors = true
    opt.confirm = true
    opt.wrap = false
    opt.swapfile = false
    opt.undofile = true
    opt.timeoutlen = 400
    opt.updatetime = 250
    opt.mouse = "a"
    opt.signcolumn = "yes:1"
    opt.splitbelow = true
    opt.splitright = true
    opt.number = true
    opt.relativenumber = true
    opt.numberwidth = 3
    opt.ruler = false
    opt.pumheight = 10
    opt.pumborder = "rounded"
    opt.pummaxwidth = 40
    opt.ignorecase = true
    opt.smartcase = true
    opt.fillchars:append({ eob = " " })

    --------------------------------------------------------------------
    -- Completion behavior
    --------------------------------------------------------------------
    opt.completeopt = { "fuzzy", "menu", "menuone", "noselect" }

    --------------------------------------------------------------------
    -- Indentation
    --------------------------------------------------------------------
    opt.expandtab = true
    opt.shiftwidth = 4
    opt.smartindent = false -- let the treesitter handle this
    opt.tabstop = 4
    opt.softtabstop = 4

    --------------------------------------------------------------------
    -- Keep all folds open by default
    --------------------------------------------------------------------
    opt.foldlevel = 99
    opt.foldlevelstart = 99
    opt.foldenable = true

    --------------------------------------------------------------------
    -- Short messages
    --------------------------------------------------------------------
    opt.shortmess:append({
        s = true,
        c = true,
        F = true,
        W = true,
        I = true,
        l = true,
    })

    --------------------------------------------------------------------
    -- Disable right-click menu
    --------------------------------------------------------------------
    cmd("aunmenu PopUp")

    --------------------------------------------------------------------
    -- Environment setup
    --------------------------------------------------------------------
    local mason_bin = fn.stdpath("data") .. "/mason/bin"
    if not env.PATH:find(vim.pesc(mason_bin), 1, true) then
        env.PATH = mason_bin .. ":" .. env.PATH
    end

    --------------------------------------------------------------------
    -- Filetype detection
    --------------------------------------------------------------------
    filetype.add({
        extension = {
            qml = "qml",
            ipy = "python",
            sh = "bash",
            bash = "bash",
            tmux = "tmux",
            dconf = "ini",
            tex = "tex",
        },
        pattern = {
            [".*/.config/hypr/.*%.conf"] = "hyprlang",
            [".*/.config/waybar/config"] = "jsonc",
            [".*/.config/zathura/.*"] = "zathurarc",
        },
    })
end

return M
