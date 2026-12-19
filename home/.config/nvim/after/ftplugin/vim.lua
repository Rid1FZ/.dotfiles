---@diagnostic disable: assign-type-mismatch

local opt = vim.opt_local
local bo = vim.bo -- always use the index form: bo[something]

if bo["buftype"] == "nofile" then
    opt.number = true
    opt.relativenumber = false
    opt.cursorline = false
    opt.signcolumn = "no"
end
