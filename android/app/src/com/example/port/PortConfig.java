package com.example.port;

/** Names this port shares between Java and native code: keep them equal to android/game/build.json ("library")
 *  and android/game/port_game.h (PORT_LOG_TAG, PORT_LOG_FILE). */
final class PortConfig {
    static String SELECTED_ID = "Solitaire";
    static String LIBRARY = "port_solitaire";      /* lib<library>.so */
    static String LOG_TAG = "Solitaire";           /* PORT_LOG_TAG */
    static String LOG_FILE = "Solitaire.log";      /* PORT_LOG_FILE, in userdata */

    static void selectGame(String id, String lib) {
        SELECTED_ID = id;
        LIBRARY = lib;
        LOG_TAG = id;
        LOG_FILE = id + ".log";
    }

    private PortConfig() {}
}
