#ifndef PORT_GAME_H
#define PORT_GAME_H
#include <stddef.h>
#include <stdint.h>

/* ------------------------------------------------------------ identity */
#ifndef PORT_GAME_NAME
#define PORT_GAME_NAME "Solitaire"
#endif

#ifndef PORT_LOG_TAG
#define PORT_LOG_TAG "Solitaire"
#endif

#ifndef PORT_LOG_FILE
#define PORT_LOG_FILE "Solitaire.log"
#endif

#ifndef PORT_CRASH_FILE
#define PORT_CRASH_FILE "Solitaire-crash.txt"
#endif

/* Keep matching your Java package (com/example/port or your renamed package) */
#define PORT_JAVA_PACKAGE "com/example/port"
#define PORT_JNI(cls, method) Java_com_example_port_##cls##_##method

/* ------------------------------------------------------- guest layout */
#ifndef PORT_GAME_ROOT
#define PORT_GAME_ROOT "C:\\Games\\Solitaire"
#endif

#ifndef PORT_GAME_BIN
#define PORT_GAME_BIN ""
#endif

#ifndef PORT_GAME_EXE
#define PORT_GAME_EXE "Solitaire.exe"
#endif

/* Avoids double backslash when PORT_GAME_BIN is empty ("") */
#define PORT_GAME_EXE_PATH PORT_GAME_ROOT "\\" PORT_GAME_EXE

#ifndef PORT_GAME_ARGS
#define PORT_GAME_ARGS ""
#endif

#ifndef PORT_GAME_STORAGE
#define PORT_GAME_STORAGE "/sdcard/win7games/Solitaire"
#endif

/* ---------------------------------------------------------- platform */
#define PORT_STEAM_APP_ID 0u
#define PORT_HOST_STACK_SIZE (64u << 20)
#define PORT_TURNIP_SYSMEM 0

/* ------------------------------------------------------------- tables */
extern const char *const port_game_pseudo_dlls[];
extern const size_t port_game_pseudo_dll_count;

typedef struct { const char *from, *to; } port_dll_alias;
extern const port_dll_alias port_game_dll_aliases[];
extern const size_t port_game_dll_alias_count;

typedef struct { const char *key, *name; uint32_t type, dword; const char *text; } port_reg_value;
extern const port_reg_value port_game_registry[];
extern const size_t port_game_registry_count;
extern const char *const port_game_registry_keys[];
extern const size_t port_game_registry_key_count;

typedef struct { const char *path, *key, *text; } port_text;
extern const port_text port_game_texts[];
extern const size_t port_game_text_count;

/* -------------------------------------------------------------- hooks */
void port_game_frame(void);
enum {
    PORT_STATE_UNKNOWN = -1,
    PORT_STATE_GAMEPLAY = 1, PORT_STATE_PROMPT = 2, PORT_STATE_NO_PLAYER = 4, PORT_STATE_MOVIE = 8,
    PORT_STATE_CINEMATIC = 16, PORT_STATE_MENU = 32, PORT_STATE_PAUSED = 64,
};
int port_game_state(void);
int port_game_hidden_file(const char *leaf);

#endif
