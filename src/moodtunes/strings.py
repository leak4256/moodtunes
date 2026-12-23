"""Interface texts."""

from __future__ import annotations


class Texts(dict[str, str]):
    """The texts of one language, and the direction it is written in."""

    def __init__(self, texts: dict[str, str], rtl: bool = False):
        super().__init__(texts)
        self.rtl = rtl


HEBREW = Texts(
    {
        "tagline": "הפנים שלך מנגנות",
        "start": "התחלה",
        "intro": "המצלמה קוראת את הבעת הפנים, והאפליקציה מלחינה לפיה מוזיקה.",
        "privacy": "התמונות מעובדות במכשיר בלבד ולא נשמרות.",
        "camera_wait": "פותח את המצלמה...",
        "camera_again": "המצלמה נעצרה, פותח אותה מחדש...",
        "looking": "מחפש פנים. כדאי לשבת מול המצלמה, באור טוב.",
        "relax": "פנים רגועות לכמה שניות, אני לומד את ההבעה הרגילה",
        "no_camera": "המצלמה לא נפתחה. אפשר לאשר גישה למצלמה ולנסות שוב, או לבחור מצב רוח מהרשימה.",
        "retry": "לנסות שוב",
        "face_says": "הפנים שלך אומרות",
        "you_chose": "בחרת",
        "playing": "מתנגן עכשיו",
        "tap": "נגיעה במצב רוח משמיעה את המוזיקה שלו",
        "back": "לחזור למצלמה",
        "timeline": "עד עכשיו",
        "mute": "השתקה",
        "unmute": "הפעלת צליל",
        "new_tune": "מנגינה חדשה",
        "recalibrate": "כיול מחדש",
        "language": "English",
        "happy": "שמחה",
        "calm": "רוגע",
        "sad": "עצב",
        "surprised": "הפתעה",
        "angry": "כעס",
        "sleepy": "עייפות",
        "tune_happy": "הצד של השמש",
        "tune_calm": "נמל שקט",
        "tune_sad": "הבוקר יבוא",
        "tune_surprised": "מה זה היה",
        "tune_angry": "גאות איטית",
        "tune_sleepy": "שעון מעורר",
    },
    rtl=True,
)

ENGLISH = Texts(
    {
        "tagline": "Your face plays the music",
        "start": "Start",
        "intro": "The camera reads your expression, and the app composes music to match.",
        "privacy": "Pictures are processed on this device and never saved.",
        "camera_wait": "Opening the camera...",
        "camera_again": "The camera stopped, opening it again...",
        "looking": "Looking for a face. Sit facing the camera, in good light.",
        "relax": "Relax your face for a few seconds, learning your usual look",
        "no_camera": "The camera did not open. Allow camera access and try again, or pick a mood from the list.",
        "retry": "Try again",
        "face_says": "Your face says",
        "you_chose": "You chose",
        "playing": "Now playing",
        "tap": "Tap a mood to hear its music",
        "back": "Back to the camera",
        "timeline": "So far",
        "mute": "Mute",
        "unmute": "Unmute",
        "new_tune": "New tune",
        "recalibrate": "Recalibrate",
        "language": "עברית",
        "happy": "Happy",
        "calm": "Calm",
        "sad": "Sad",
        "surprised": "Surprised",
        "angry": "Angry",
        "sleepy": "Sleepy",
        "tune_happy": "Sunny Side",
        "tune_calm": "Quiet Harbor",
        "tune_sad": "Morning Will Come",
        "tune_surprised": "What Was That",
        "tune_angry": "Slow Tide",
        "tune_sleepy": "Wake Up Call",
    }
)
