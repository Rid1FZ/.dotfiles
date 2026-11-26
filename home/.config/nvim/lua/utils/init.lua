---@class Utils
local M = {}

local contains = vim.tbl_contains
local wo = vim.wo -- always use the index form: wo[something]
local bo = vim.bo -- always use the index form: bo[something]
local api = vim.api
local log_levels = vim.log.levels
local notify = vim.notify
local treesitter = vim.treesitter
local schedule = vim.schedule
local format = string.format
local defer_fn = vim.defer_fn

---@type table<integer, string>
local project_root_cache = {}

---@type string[]
local root_markers = {
    ".git",
    ".hg",
    ".svn",
    "package.json",
    "Cargo.toml",
    "go.mod",
    "pyproject.toml",
    "Makefile",
}

---Set highlighting
---@param name string The highlight group name
---@param val vim.api.keyset.highlight The highlight attributes
---@return nil
M.highlight = function(name, val) api.nvim_set_hl(0, name, val) end

---Trailing-edge debounce for a single-instance timer.
---Returns the debounced function and a cancel function.
---@param fn function
---@param ms integer
---@return fun(...), fun()
M.debounce = function(fn, ms)
    local timer = nil

    local function cancel()
        if timer then
            timer:stop()
            timer:close()
            timer = nil
        end
    end

    local function executor(...)
        local args = { ... }

        cancel()
        timer = defer_fn(function()
            timer = nil
            fn(unpack(args))
        end, ms)
    end

    return executor, cancel
end

---Trailing-edge debounce keyed by an arbitrary value (e.g. bufnr).
---All timers share one table managed inside the closure.
---@param fn fun(key: any, ...)
---@param ms integer
---@return fun(key: any, ...)
M.debounce_by_key = function(fn, ms)
    local timers = {}

    return function(key, ...)
        local t = timers[key]
        if t then
            t:stop()
            t:close()
        end

        local args = { ... }
        timers[key] = defer_fn(function()
            timers[key] = nil
            fn(key, unpack(args))
        end, ms)
    end
end

---Start treesitter for current buffer
---@param bufnr integer Buffer number
---@param winnr integer Window number
---@return nil
M.start_treesitter = function(bufnr, winnr)
    local filetype = bo[bufnr].filetype
    local parser = treesitter.get_parser(bufnr, nil, { error = false })

    if not parser then
        local ok, config = pcall(require, "tree-sitter-manager.config")
        if not ok then
            return
        end

        if not contains(config.languages, filetype) then
            return
        end

        notify(format("[treesitter] parser for '%s' is available but not installed", filetype), log_levels.INFO)
        return
    end

    treesitter.start(bufnr)
    wo[winnr][0].foldmethod = "expr"
    wo[winnr][0].foldexpr = "v:lua.vim.treesitter.foldexpr()" -- NOTE: only wo[winnr][0] is currently supported
end

---Load keymappings for specific plugin
---@param section? string
---@param mapping_opt? table
---@return nil
M.load_mappings = function(section, mapping_opt)
    if not section then
        section = "general"
    end
    if not mapping_opt then
        mapping_opt = {}
    end

    schedule(function()
        local mappings = require("mappings")
        mappings[section](mapping_opt)
    end)
end

---Return the line ending string for a buffer based on its 'fileformat'.
---@param bufnr integer
---@return string "\n", "\r\n", or "\r"
M.buf_line_ending = function(bufnr)
    local ff = vim.bo[bufnr].fileformat
    return ff == "dos" and "\r\n" or ff == "mac" and "\r" or "\n"
end

---Find the project root directory for a given buffer.
---@param bufnr? integer Defaults to the current buffer
---@return string Project root path
M.get_project_root = function(bufnr)
    bufnr = bufnr or api.nvim_get_current_buf()

    if project_root_cache[bufnr] then
        return project_root_cache[bufnr]
    end

    local file = api.nvim_buf_get_name(bufnr)
    if file == "" then
        local cwd = vim.uv.cwd() or ""
        project_root_cache[bufnr] = cwd
        return cwd --[[@as string]]
    end

    local root = vim.fs.root(file, root_markers) or vim.uv.cwd()

    project_root_cache[bufnr] = root
    return root --[[@as string]]
end

-- Clear caches
api.nvim_create_autocmd({ "BufDelete", "BufFilePost", "DirChanged" }, {
    group = api.nvim_create_augroup("UtilsClearCache", { clear = true }),
    callback = function(args)
        if args.event == "DirChanged" then
            project_root_cache = {} -- Flush everything if global directory changes
        else
            project_root_cache[args.buf] = nil
        end
    end,
})

return M
