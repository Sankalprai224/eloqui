package app.eloqui.mobile;

import java.util.Locale;

/** The kind of English to listen for and speak: the phone's own, if it is English. */
final class English {
    static Locale locale() {
        Locale phone = Locale.getDefault();
        return phone.getLanguage().equals("en") ? phone : Locale.US;
    }
}
