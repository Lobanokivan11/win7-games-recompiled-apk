package com.example.port;

import android.app.Activity;
import android.content.Intent;
import android.content.res.AssetManager;
import android.os.Bundle;
import android.widget.ArrayAdapter;
import android.widget.ListView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class GameSelectorActivity extends Activity {
    private static class GameEntry {
        String id, title, lib, exe, assetDir;
        @Override public String toString() { return title; }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        ListView listView = new ListView(this);
        setContentView(listView);

        List<GameEntry> games = loadManifest();
        ArrayAdapter<GameEntry> adapter = new ArrayAdapter<>(
            this, android.R.layout.simple_list_item_1, games
        );
        listView.setAdapter(adapter);

        listView.setOnItemClickListener((parent, view, position, id) -> {
            GameEntry selected = games.get(position);
            Toast.makeText(this, "Preparing " + selected.title + "...", Toast.LENGTH_SHORT).show();
            new Thread(() -> {
                try {
                    File targetDir = new File(getExternalFilesDir(null), selected.id);
                    extractAssetDir(getAssets(), selected.assetDir, targetDir);
                    PortConfig.selectGame(selected.id, selected.lib, selected.exe, selected.assetDir);

                    Intent intent = new Intent(this, GameActivity.class);
                    intent.putExtra("GAME_ID", selected.id);
                    intent.putExtra("GAME_DIR", targetDir.getAbsolutePath());
                    intent.putExtra("GAME_EXE", selected.exe);
                    intent.putExtra("GAME_LIB", selected.lib);
                    runOnUiThread(() -> startActivity(intent));
                } catch (Exception e) {
                    runOnUiThread(() -> Toast.makeText(this, "Error: " + e.getMessage(), Toast.LENGTH_LONG).show());
                }
            }).start();
        });
    }

    private List<GameEntry> loadManifest() {
        List<GameEntry> list = new ArrayList<>();
        try (InputStream is = getAssets().open("multi_game_manifest.json")) {
            byte[] buf = new byte[is.available()];
            is.read(buf);
            JSONArray arr = new JSONArray(new String(buf, StandardCharsets.UTF_8));
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.getJSONObject(i);
                GameEntry g = new GameEntry();
                g.id = o.getString("id");
                g.title = o.getString("title");
                g.lib = o.getString("lib");
                g.exe = o.getString("exe");
                g.assetDir = o.getString("asset_dir");
                list.add(g);
            }
        } catch (Exception e) {
            e.printStackTrace();
        }
        return list;
    }

    private void extractAssetDir(AssetManager am, String assetPath, File outDir) throws IOException {
        String[] children = am.list(assetPath);
        if (children == null || children.length == 0) {
            outDir.getParentFile().mkdirs();
            if (outDir.exists() && outDir.length() > 0) return; // Skip if already extracted
            try (InputStream in = am.open(assetPath); OutputStream out = new FileOutputStream(outDir)) {
                byte[] buf = new byte[65536];
                int len;
                while ((len = in.read(buf)) > 0) out.write(buf, 0, len);
            }
        } else {
            outDir.mkdirs();
            for (String child : children) {
                extractAssetDir(am, assetPath + "/" + child, new File(outDir, child));
            }
        }
    }
}
