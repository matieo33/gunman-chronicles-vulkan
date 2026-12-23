# client.dll: HUD, input, view and client-side weapon prediction.
# Same files and order as the original VC6 project (cl_dll.dsp).
add_library(gunman_client SHARED
  dmlcross.cpp
  ev_hldm.cpp
  ../dlls/beamgun.cpp
  ../dlls/dml.cpp
  ../dlls/dmlgrenade.cpp
  ../dlls/fists.cpp
  ../dlls/gausspistol.cpp
  ../dlls/minigun.cpp
  ../dlls/shotgun.cpp
  ../dlls/spchemicalgun.cpp
  hl/hl_baseentity.cpp
  hl/hl_events.cpp
  hl/hl_objects.cpp
  hl/hl_weapons.cpp
  zoom.cpp
  admin_key.cpp
  ammo.cpp
  ammo_secondary.cpp
  ammohistory.cpp
  battery.cpp
  cdll_int.cpp
  com_weapons.cpp
  death.cpp
  demo.cpp
  entity.cpp
  ev_common.cpp
  events.cpp
  flashlight.cpp
  geiger.cpp
  health.cpp
  hud.cpp
  hud_msg.cpp
  hud_redraw.cpp
  hud_servers.cpp
  hud_update.cpp
  in_camera.cpp
  input.cpp
  inputw32.cpp
  menu.cpp
  message.cpp
  parsemsg.cpp
  ../pm_shared/pm_debug.c
  ../pm_shared/pm_math.c
  ../pm_shared/pm_shared.c
  saytext.cpp
  status_icons.cpp
  statusbar.cpp
  tank.cpp
  text_message.cpp
  train.cpp
  tri.cpp
  util.cpp
  vgui_AmmoPanel.cpp
  vgui_ClassMenu.cpp
  vgui_ConsolePanel.cpp
  vgui_ControlConfigPanel.cpp
  vgui_CustomizationMenu.cpp
  vgui_CustomObjects.cpp
  vgui_HudDeathNotice.cpp
  placeholder_object.cpp
  vgui_HudID.cpp
  vgui_HudWeaponStatus.cpp
  vgui_int.cpp
  vgui_MOTDWindow.cpp
  vgui_SchemeManager.cpp
  vgui_ScorePanel.cpp
  vgui_ServerBrowser.cpp
  vgui_TeamFortressViewport.cpp
  vgui_teammenu.cpp
  vgui_Temperature.cpp
  view.cpp
  "${PROJECT_SOURCE_DIR}/src/compat/gc_makestring_client.cpp"
  $<TARGET_OBJECTS:freevgui_obj>
)
set_target_properties(gunman_client PROPERTIES OUTPUT_NAME client PREFIX "")
target_compile_definitions(gunman_client PRIVATE CLIENT_DLL)
# Valve's VGUI1 headers; freevgui implements the same API and vtable order.
target_include_directories(gunman_client PRIVATE "${PROJECT_SOURCE_DIR}/src/game/utils/vgui/include")
target_link_libraries(gunman_client PRIVATE gunman_common winmm wsock32 user32 gdi32 advapi32 bcrypt crypt32)
