local kitty = require("utils.kitty")

if not kitty.enabled then
    return
end

local group = vim.api.nvim_create_augroup("KittyIsNvim", { clear = true })

vim.api.nvim_create_autocmd({ "UIEnter", "VimResume" }, {
    group = group,
    desc = "Set Kitty IS_NVIM user variable",
    callback = function() kitty.set_user_var("IS_NVIM", "1") end,
})

vim.api.nvim_create_autocmd({ "VimLeave", "VimSuspend" }, {
    group = group,
    desc = "Unset Kitty IS_NVIM user variable",
    callback = function() kitty.set_user_var("IS_NVIM", nil) end,
})

-- Handle manual :source or lazy loading after UIEnter has already fired
kitty.set_user_var("IS_NVIM", "1")
