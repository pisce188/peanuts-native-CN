package dev.peanuts.app;

import android.content.Context;
import android.text.Editable;
import android.util.AttributeSet;
import android.widget.RadioButton;

/**
 * The app's RadioButton whose text the phone's language shows: as TrTextView, for the screens that build one of these directly.
 */
public class TrRadioButton extends RadioButton {
    private CharSequence given, shown;

    public TrRadioButton(Context c) { super(c); }
    public TrRadioButton(Context c, AttributeSet a) { super(c, a); }
    public TrRadioButton(Context c, AttributeSet a, int d) { super(c, a, d); }

    @Override public void setText(CharSequence text, BufferType type) {
        CharSequence t = text == null ? null : Tr.t(text);
        given = t == null || t == text ? null : text;
        shown = t;
        super.setText(t, type);
    }

    @Override public void setContentDescription(CharSequence d) { super.setContentDescription(d == null ? null : Tr.t(d)); }

    @Override public CharSequence getText() {
        CharSequence cur = super.getText();
        if (given == null || shown == null || cur == null || cur instanceof Editable) return cur;
        return cur.toString().contentEquals(shown) ? given : cur;
    }
}
