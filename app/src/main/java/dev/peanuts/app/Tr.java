package dev.peanuts.app;

import android.content.Context;
import android.content.res.AssetManager;
import android.util.Log;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The app's Chinese text (zh_CN) at run time. Every screen is written in English (AGENTS.md, "English everywhere"), and a
 * label goes through here on its way to a view when the phone's language is Chinese: the words are looked up in the
 * dictionary (l10n/zh_CN.tsv) and then in its rules (l10n/zh_CN.patterns.tsv), both copied into the APK's assets by
 * tools/l10n/sync.py. A text neither one knows shows as it was written, and a phone set to another language shows every
 * text in English (Tr.on). The Chinese is the fork's own: no text of the game or of the phone's own UI is changed.
 */
public final class Tr {
    private Tr() {}

    private static final Map<String, String> EXACT = new HashMap<>();
    private static final List<Pattern> PATTERNS = new ArrayList<>();
    private static final List<String> RULES = new ArrayList<>();
    private static final Map<String, String> CACHE = new HashMap<>();   // English -> Chinese, "" for neither the words nor a rule matching
    private static boolean loaded;

    /** Reads the dictionary from the assets; called first thing in every process (NxApp.onCreate) */
    public static void init(Context c) {
        synchronized (Tr.class) {
            if (loaded) return;
            loaded = true;
            try {
                AssetManager a = c.getAssets();
                for (String line : lines(a, "l10n/zh_CN.tsv")) {
                    int tab = line.indexOf('\t');
                    if (tab > 0) EXACT.put(line.substring(0, tab), line.substring(tab + 1));
                }
                for (String line : lines(a, "l10n/zh_CN.patterns.tsv")) {
                    int tab = line.indexOf('\t');
                    if (tab <= 0) continue;
                    PATTERNS.add(Pattern.compile(line.substring(0, tab), Pattern.DOTALL));
                    RULES.add(line.substring(tab + 1));
                }
            } catch (IOException | RuntimeException e) {
                EXACT.clear();
                PATTERNS.clear();
                RULES.clear();
                Log.w("Peanuts", "the Chinese dictionary could not be read: " + e);
            }
        }
    }

    private static List<String> lines(AssetManager a, String name) throws IOException {
        List<String> out = new ArrayList<>();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(a.open(name), "UTF-8"))) {
            String line;
            while ((line = r.readLine()) != null) {
                if (line.isEmpty() || line.startsWith("#")) continue;
                out.add(line);
            }
        }
        return out;
    }

    /** Whether the phone's language is Chinese (any region): the texts show in Chinese then, and only then */
    public static boolean on() {
        String l = Locale.getDefault().getLanguage();
        return l != null && l.startsWith("zh");
    }

    /** The Chinese of a text, as it is on the screen; the text itself when the language is not Chinese or nothing matches */
    public static CharSequence t(CharSequence s) {
        if (s == null || s.length() == 0 || s instanceof android.text.Spanned || !on()) return s;
        String str = s.toString();
        if (hasHan(str)) return s;   // already Chinese: the screens hand a label they read back (SettingsPage) here twice
        String out = look(str);
        return out == null ? s : out;
    }

    /** The English of a text; the text itself when the language is not Chinese or nothing matches */
    public static String t(String s) {
        if (s == null || s.isEmpty() || !on()) return s;
        if (hasHan(s)) return s;
        String out = look(s);
        return out == null ? s : out;
    }

    private static boolean hasHan(String s) {
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch >= 0x4E00 && ch <= 0x9FFF) return true;
        }
        return false;
    }

    private static String look(String text) {
        String hit = CACHE.get(text);
        if (hit != null) return hit.isEmpty() ? null : hit;
        String out = translate(text, 2);
        if (CACHE.size() < 8192) CACHE.put(text, out == null ? "" : out);
        return out;
    }

    /** The words' exact Chinese, else the first rule that matches the whole text; null when neither does */
    private static String translate(String text, int depth) {
        String e = EXACT.get(text);
        if (e != null) return e;
        if (depth <= 0) return null;
        for (int i = 0; i < PATTERNS.size(); i++) {
            Matcher m = PATTERNS.get(i).matcher(text);
            if (!m.matches()) continue;
            return fill(RULES.get(i), m, depth - 1);
        }
        return null;
    }

    /** A rule's Chinese, with $1..$9 the captured parts of the English (each put through Tr in turn), $$ a dollar sign */
    private static String fill(String rule, Matcher m, int depth) {
        StringBuilder b = new StringBuilder();
        for (int k = 0; k < rule.length(); k++) {
            char ch = rule.charAt(k);
            if (ch != '$' || k + 1 >= rule.length()) {
                b.append(ch);
                continue;
            }
            char n = rule.charAt(++k);
            if (n == '$') {
                b.append('$');
            } else if (n >= '0' && n <= '9' && n - '0' <= m.groupCount()) {
                String g = m.group(n - '0');
                if (g == null) continue;
                String t = translate(g, depth);
                b.append(t != null ? t : g);
            } else {
                b.append('$').append(n);
            }
        }
        return b.toString();
    }
}
