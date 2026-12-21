# dllprobe loads a DLL outside the engine and reports why it fails (exceptions with module+RVA stacks).
add_executable(dllprobe dllprobe.c)
target_link_libraries(dllprobe PRIVATE user32)

add_test(NAME load_client_dll COMMAND dllprobe $<TARGET_FILE:gunman_client>
         Initialize HUD_Init HUD_Redraw GetVGUISupportAPI)
add_test(NAME load_server_dll COMMAND dllprobe $<TARGET_FILE:gunman_server>
         GiveFnptrsToDll GetEntityAPI GetNewDLLFunctions worldspawn player)
