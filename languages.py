"""
All languages the agent supports, in one place.

These are the 11 languages Sarvam can BOTH hear (STT) and speak (TTS).
To add or remove a language, edit only this file.

NOTE: the greeting/retry lines for languages other than Telugu and English
were machine-written. Ask a native speaker to check them before a real demo.
"""

LANGUAGES = {
    "te-IN": {
        "name": "Telugu", "native": "తెలుగు",
        "greeting": "నమస్కారం! నేను రైతు మిత్ర. మీ పంటకు ఏ సమస్య వచ్చిందో చెప్పండి.",
        "retry": "క్షమించండి, వినిపించలేదు. మైక్ దగ్గరగా పెట్టి మళ్ళీ చెప్పండి.",
    },
    "en-IN": {
        "name": "English", "native": "English",
        "greeting": "Hello! I am Rythu Mitra. Tell me what problem you are seeing in your crop.",
        "retry": "Sorry, I could not hear you. Please hold the phone closer and say it again.",
    },
    "hi-IN": {
        "name": "Hindi", "native": "हिन्दी",
        "greeting": "नमस्ते! मैं रैतु मित्र हूँ। बताइए, आपकी फसल में क्या समस्या है?",
        "retry": "माफ़ कीजिए, सुनाई नहीं दिया। कृपया फिर से बोलिए।",
    },
    "ta-IN": {
        "name": "Tamil", "native": "தமிழ்",
        "greeting": "வணக்கம்! நான் ரைது மித்ரா. உங்கள் பயிரில் என்ன பிரச்சனை என்று சொல்லுங்கள்.",
        "retry": "மன்னிக்கவும், கேட்கவில்லை. மீண்டும் சொல்லுங்கள்.",
    },
    "kn-IN": {
        "name": "Kannada", "native": "ಕನ್ನಡ",
        "greeting": "ನಮಸ್ಕಾರ! ನಾನು ರೈತ ಮಿತ್ರ. ನಿಮ್ಮ ಬೆಳೆಗೆ ಏನು ಸಮಸ್ಯೆ ಆಗಿದೆ ಎಂದು ಹೇಳಿ.",
        "retry": "ಕ್ಷಮಿಸಿ, ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
    },
    "ml-IN": {
        "name": "Malayalam", "native": "മലയാളം",
        "greeting": "നമസ്കാരം! ഞാൻ റൈതു മിത്ര. നിങ്ങളുടെ വിളയ്ക്ക് എന്ത് പ്രശ്നമാണെന്ന് പറയൂ.",
        "retry": "ക്ഷമിക്കണം, കേട്ടില്ല. ദയവായി വീണ്ടും പറയൂ.",
    },
    "mr-IN": {
        "name": "Marathi", "native": "मराठी",
        "greeting": "नमस्कार! मी रयतु मित्र. तुमच्या पिकाला काय समस्या आहे ते सांगा.",
        "retry": "माफ करा, ऐकू आलं नाही. कृपया पुन्हा सांगा.",
    },
    "bn-IN": {
        "name": "Bengali", "native": "বাংলা",
        "greeting": "নমস্কার! আমি রায়তু মিত্র। আপনার ফসলে কী সমস্যা হচ্ছে বলুন।",
        "retry": "দুঃখিত, শুনতে পাইনি। আবার বলুন।",
    },
    "gu-IN": {
        "name": "Gujarati", "native": "ગુજરાતી",
        "greeting": "નમસ્તે! હું રૈતુ મિત્ર છું. તમારા પાકમાં શું સમસ્યા છે તે કહો.",
        "retry": "માફ કરશો, સંભળાયું નહીં. ફરીથી કહો.",
    },
    "pa-IN": {
        "name": "Punjabi", "native": "ਪੰਜਾਬੀ",
        "greeting": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਰੈਤੂ ਮਿੱਤਰ ਹਾਂ। ਦੱਸੋ, ਤੁਹਾਡੀ ਫ਼ਸਲ ਵਿੱਚ ਕੀ ਸਮੱਸਿਆ ਹੈ?",
        "retry": "ਮਾਫ਼ ਕਰਨਾ, ਸੁਣਾਈ ਨਹੀਂ ਦਿੱਤਾ। ਕਿਰਪਾ ਕਰਕੇ ਫਿਰ ਬੋਲੋ।",
    },
    "od-IN": {
        "name": "Odia", "native": "ଓଡ଼ିଆ",
        "greeting": "ନମସ୍କାର! ମୁଁ ରୈତୁ ମିତ୍ର। ଆପଣଙ୍କ ଫସଲରେ କଣ ସମସ୍ୟା ହେଉଛି କୁହନ୍ତୁ।",
        "retry": "କ୍ଷମା କରିବେ, ଶୁଣିପାରିଲି ନାହିଁ। ଦୟାକରି ପୁଣି କୁହନ୍ତୁ।",
    },
}

DEFAULT = "te-IN"


def valid(code: str | None) -> str:
    """Return the code if we support it, else the default."""
    return code if code in LANGUAGES else DEFAULT


def names_for_prompt() -> str:
    return ", ".join(f"{v['name']} ({k})" for k, v in LANGUAGES.items())
