return {
    filetype = { "cmake" },
    command = "cmakefmt",
    args = {"--stdin-path", "$FILENAME",  "-"  },
    root_markers = { ".cmakefmt.toml", ".cmakefmt.yaml", ".cmakefmt.yml", ".git" },
}
