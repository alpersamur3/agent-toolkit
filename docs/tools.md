# Tool Reference

Generated dynamically — call `agent-toolkit-http` then `GET /tools` for the full JSON schema list, or `tools/list` over MCP.

## Quick categories

### screen
- `screen.screenshot_full(path?, as_base64?, monitor?)`
- `screen.screenshot_region(x, y, width, height, path?, as_base64?)`
- `screen.screenshot_window(title_contains, path?, as_base64?)`
- `screen.get_screen_info()`
- `screen.get_pixel_color(x, y)`

### vision
- `vision.find_element_by_image(template_path, threshold?, region_*?)` — template match → center coords
- `vision.find_text_on_screen(query?, lang?, case_sensitive?)` — OCR
- `vision.compare_screenshots(path_a, path_b)`

### input
- `input.key_press(key)`
- `input.key_combo(combo)` — `"ctrl+shift+esc"`, `"win+d"`, `"alt+tab"`...
- `input.key_hold(key)` / `input.key_release(key)`
- `input.type_text(text, delay?)`
- `input.shortcut(name)` — presets: `show_desktop, alt_tab, task_manager, lock_screen, run_dialog, explorer, settings, snip, clipboard_history, close_window, screenshot_clip, switch_desktop_left/right, new_desktop, minimize_all, power_user_menu`
- `input.mouse_move(x, y, smooth?, duration?)`
- `input.mouse_click(x?, y?, button?, clicks?)`
- `input.mouse_drag(x1, y1, x2, y2, button?, duration?)`
- `input.mouse_scroll(dx?, dy?)`
- `input.get_cursor_position()`

### shell
- `shell.run_cmd(command, cwd?, timeout?)`
- `shell.run_powershell(script, cwd?, timeout?)`
- `shell.run_as_admin(command, args?)` — UAC elevation
- `shell.run_background(command, cwd?, use_powershell?)` → handle
- `shell.read_output(handle, max_chars?)`
- `shell.kill_background(handle)`

### process
- `process.list(name_contains?, limit?)`
- `process.get_info(pid)`
- `process.launch(path, args?, cwd?, detach?)`
- `process.kill(pid, force?)`
- `process.kill_by_name(name, force?)`
- `process.set_priority(pid, level)` — idle/below_normal/normal/above_normal/high/realtime
- `process.open_task_manager()`

### window
- `window.list(visible_only?)`
- `window.get_active()`
- `window.focus(title)` / `move/minimize/maximize/close(title, ...)`
- `window.get_ui_tree(title?, depth?)` — UI Automation tree
- `window.click_ui_element(name?, automation_id?, control_type?, window_title?)` — mouseless click

### browser (Chrome via CDP/Playwright)
- `browser.launch(headless?, url?)` / `browser.attach()` / `browser.close()`
- `browser.navigate(url, wait_until?)`
- `browser.eval_js(expression)`
- `browser.query_selector(selector, limit?)` / `browser.click_selector(selector)` / `browser.type_in_selector(selector, text)`
- `browser.get_html(max_chars?)`
- `browser.screenshot(path?, full_page?, as_base64?)`
- `browser.get_console_logs(clear?, limit?)`
- `browser.get_network(clear?, limit?, url_contains?)`
- `browser.get_performance()`
- `browser.get_computed_styles(selector)`
- `browser.emulate_device(preset?, width?, height?, user_agent?)` — `mobile|tablet|desktop`
- `browser.devtools_open()`
- `browser.list_tabs()` / `browser.switch_tab(index)` / `browser.new_tab(url?)`

### filesystem (sandboxable)
- `filesystem.read(path, binary?, max_bytes?)`
- `filesystem.write(path, text?, binary_b64?, create_dirs?)` / `filesystem.append(path, text)`
- `filesystem.list(path, recursive?, pattern?)` / `filesystem.search(root, pattern?, content_contains?)`
- `filesystem.move/copy/delete/zip/unzip/get_info`

### system
- `system.get_info()` / `system.network_info()`
- `system.get_clipboard()` / `system.set_clipboard(text)`
- `system.volume_set(level)` / `system.volume_mute()` / `system.brightness_set(level)`
- `system.lock_screen()` / `system.sleep()` / `system.shutdown(delay?)` / `system.restart(delay?)` / `system.cancel_shutdown()`
- `system.env_get(name?)` / `system.env_set(name, value, persistent?)`
- `system.registry_read(hive, key, value_name?)` / `system.registry_write(hive, key, value_name, value, type?)`
- `system.get_installed_apps()`

### macro
- `macro.start_recording()` → `macro.stop_recording(save_path?)` → `macro.replay(events?, file_path?, speed?)`

## Example agent prompt

> Always prefer in this order: shell/CDP/JS > keyboard shortcuts > UI Automation tree > template/OCR + mouse coords. Use `input.shortcut("task_manager")` not `mouse_click`. Use `browser.eval_js` not `browser.click_selector` when the action is purely DOM. Take a screenshot before any uncertain mouse action and verify after.
