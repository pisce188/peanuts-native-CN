package dev.peanuts.app;

import android.content.Context;
import android.text.Editable;
import android.util.AttributeSet;
import android.widget.TextView;

/**
 * A TextView whose text the phone's language shows (dev.peanuts.app.Tr): setText, setHint and setContentDescription hand
 * the words to Tr, and getText still answers the English that was set. The screens read a label back to find its row, its
 * icon or its section (SettingsPage.title, GamePage.title, SettingsSections.place), so what they get must stay English.
 */
public class TrTextView extends TextView {
    private CharSequence given, shown;

    public TrTextView(Context c) { super(c); }
    public TrTextView(Context c, AttributeSet a) { super(c, a); }
    public TrTextView(Context c, AttributeSet a, int d) { super(c, a, d); }

    @Override public void setText(CharSequence text, BufferType type) {
        CharSequence t = text == null ? null : Tr.t(text);
        given = t == null || t == text ? null : text;
        shown = t;
        super.setText(t, type);
    }

    @Override public void setContentDescription(CharSequence d) { super.setContentDescription(d == null ? null : Tr.t(d)); }

    /** The English the view was given while that is what it shows; the text itself once anything (a field's typing) changed it */
    @Override public CharSequence getText() {
        CharSequence cur = super.getText();
        if (given == null || shown == null || cur == null || cur instanceof Editable) return cur;
        return cur.toString().contentEquals(shown) ? given : cur;
    }
}
