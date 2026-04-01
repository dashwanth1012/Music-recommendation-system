import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

import type { LanguageCode } from '../types'

type TranslationValue = string | number
type Dictionary = Record<string, Record<LanguageCode, string>>

const dictionary = {
  document_title: {
    en: 'Emotion Music Intelligence',
    hi: 'इमोशन म्यूज़िक इंटेलिजेंस',
    te: 'ఎమోషన్ మ్యూజిక్ ఇంటెలిజెన్స్',
  },
  app_title: {
    en: 'Emotion Music Intelligence',
    hi: 'इमोशन म्यूज़िक इंटेलिजेंस',
    te: 'ఎమోషన్ మ్యూజిక్ ఇంటెలిజెన్స్',
  },
  dashboard: {
    en: 'Dashboard',
    hi: 'डैशबोर्ड',
    te: 'డ్యాష్‌బోర్డ్',
  },
  detect: {
    en: 'Camera Detection',
    hi: 'कैमरा पहचान',
    te: 'కెమెరా గుర్తింపు',
  },
  analytics: {
    en: 'Analytics',
    hi: 'विश्लेषण',
    te: 'విశ్లేషణ',
  },
  recommendations: {
    en: 'Recommendations',
    hi: 'सिफारिशें',
    te: 'సిఫార్సులు',
  },
  feedback: {
    en: 'Feedback',
    hi: 'फ़ीडबैक',
    te: 'అభిప్రాయం',
  },
  logout: {
    en: 'Logout',
    hi: 'लॉगआउट',
    te: 'లాగ్ అవుట్',
  },
  login: {
    en: 'Login',
    hi: 'लॉगिन',
    te: 'లాగిన్',
  },
  signup: {
    en: 'Sign Up',
    hi: 'साइन अप',
    te: 'సైన్ అప్',
  },
  language_select: {
    en: 'Select Language',
    hi: 'भाषा चुनें',
    te: 'భాషను ఎంచుకోండి',
  },
  language_label: {
    en: 'Language',
    hi: 'भाषा',
    te: 'భాష',
  },
  language_option_en: {
    en: 'English',
    hi: 'अंग्रेज़ी',
    te: 'ఇంగ్లీష్',
  },
  language_option_hi: {
    en: 'Hindi',
    hi: 'हिंदी',
    te: 'హిందీ',
  },
  language_option_te: {
    en: 'Telugu',
    hi: 'तेलुगु',
    te: 'తెలుగు',
  },
  language_native_en: {
    en: 'English',
    hi: 'English',
    te: 'English',
  },
  language_native_hi: {
    en: 'हिंदी',
    hi: 'हिंदी',
    te: 'హిందీ',
  },
  language_native_te: {
    en: 'తెలుగు',
    hi: 'తెలుగు',
    te: 'తెలుగు',
  },
  language_saved: {
    en: 'Language updated',
    hi: 'भाषा अपडेट हुई',
    te: 'భాష అప్డేట్ అయింది',
  },
  language_update_failed: {
    en: 'Could not save language preference',
    hi: 'भाषा पसंद सहेजी नहीं जा सकी',
    te: 'భాష ప్రాధాన్యతను సేవ్ చేయలేకపోయాము',
  },
  authenticating_session: {
    en: 'Authenticating session...',
    hi: 'सत्र प्रमाणित किया जा रहा है...',
    te: 'సెషన్ ధృవీకరణ జరుగుతోంది...',
  },
  email: {
    en: 'Email',
    hi: 'ईमेल',
    te: 'ఇమెయిల్',
  },
  password: {
    en: 'Password',
    hi: 'पासवर्ड',
    te: 'పాస్‌వర్డ్',
  },
  display_name: {
    en: 'Display Name',
    hi: 'डिस्प्ले नाम',
    te: 'ప్రదర్శన పేరు',
  },
  login_subtitle: {
    en: 'Access your language-based music profile.',
    hi: 'अपनी भाषा-आधारित संगीत प्रोफ़ाइल खोलें।',
    te: 'మీ భాష ఆధారిత సంగీత ప్రొఫైల్‌ను తెరవండి.',
  },
  signup_subtitle: {
    en: 'Create your secure account for language-based recommendations.',
    hi: 'भाषा-आधारित सिफारिशों के लिए सुरक्षित खाता बनाएं।',
    te: 'భాష ఆధారిత సిఫార్సుల కోసం సురక్షిత ఖాతా సృష్టించండి.',
  },
  signup_language_hint: {
    en: 'This language controls all website text and recommendations.',
    hi: 'यही भाषा वेबसाइट के सभी टेक्स्ट और सिफारिशों को नियंत्रित करेगी।',
    te: 'ఈ భాషతోనే వెబ్‌సైట్‌లోని అన్ని టెక్స్ట్‌లు మరియు సిఫార్సులు నియంత్రించబడతాయి.',
  },
  creating_account: {
    en: 'Creating account...',
    hi: 'खाता बनाया जा रहा है...',
    te: 'ఖాతా సృష్టిస్తున్నారు...',
  },
  signing_in: {
    en: 'Signing in...',
    hi: 'लॉगिन हो रहा है...',
    te: 'లాగిన్ అవుతోంది...',
  },
  already_have_account: {
    en: 'Already have an account?',
    hi: 'पहले से खाता है?',
    te: 'ఇప్పటికే ఖాతా ఉందా?',
  },
  new_user: {
    en: 'New user?',
    hi: 'नए उपयोगकर्ता?',
    te: 'కొత్త వినియోగదారా?',
  },
  account_created: {
    en: 'Account created',
    hi: 'खाता बन गया',
    te: 'ఖాతా సృష్టించబడింది',
  },
  signup_failed: {
    en: 'Signup failed. Use a unique email and password length >= 8.',
    hi: 'साइन अप असफल रहा। अलग ईमेल और कम से कम 8 अक्षरों का पासवर्ड रखें।',
    te: 'సైన్ అప్ విఫలమైంది. వేరే ఇమెయిల్ మరియు కనీసం 8 అక్షరాల పాస్‌వర్డ్ ఉపయోగించండి.',
  },
  login_success: {
    en: 'Login successful',
    hi: 'लॉगिन सफल',
    te: 'లాగిన్ విజయవంతం',
  },
  invalid_credentials: {
    en: 'Invalid credentials. Please verify email/password.',
    hi: 'अमान्य विवरण। कृपया ईमेल/पासवर्ड जांचें।',
    te: 'చెల్లని వివరాలు. ఇమెయిల్/పాస్‌వర్డ్‌ను తనిఖీ చేయండి.',
  },
  choose_interface_language: {
    en: 'Choose interface language. Your preference will be saved and used after authentication.',
    hi: 'इंटरफेस भाषा चुनें। आपकी पसंद सहेजी जाएगी और लॉगिन के बाद उपयोग होगी।',
    te: 'ఇంటర్‌ఫేస్ భాషను ఎంచుకోండి. మీ ఎంపిక సేవ్ చేసి లాగిన్ తర్వాత ఉపయోగిస్తాము.',
  },
  go_login: {
    en: 'Go to Login',
    hi: 'लॉगिन पर जाएँ',
    te: 'లాగిన్‌కు వెళ్లండి',
  },
  go_signup: {
    en: 'Go to Sign Up',
    hi: 'साइन अप पर जाएँ',
    te: 'సైన్ అప్‌కు వెళ్లండి',
  },
  loading_dashboard: {
    en: 'Loading dashboard intelligence...',
    hi: 'डैशबोर्ड जानकारी लोड हो रही है...',
    te: 'డ్యాష్‌బోర్డ్ సమాచారం లోడ్ అవుతోంది...',
  },
  dashboard_load_error: {
    en: 'Unable to load dashboard metrics. Please try again.',
    hi: 'डैशबोर्ड मेट्रिक्स लोड नहीं हुए। कृपया फिर से प्रयास करें।',
    te: 'డ్యాష్‌బోర్డ్ మెట్రిక్స్ లోడ్ కాలేదు. దయచేసి మళ్లీ ప్రయత్నించండి.',
  },
  mood_command_center: {
    en: 'Mood Command Center',
    hi: 'मूड कमांड सेंटर',
    te: 'మూడ్ కమాండ్ సెంటర్',
  },
  mood_command_center_subtitle: {
    en: 'Live emotional summary and recommendation performance.',
    hi: 'लाइव भावनात्मक सारांश और सिफारिश प्रदर्शन।',
    te: 'ప్రత్యక్ష భావోద్వేగ సారాంశం మరియు సిఫార్సుల పనితీరు.',
  },
  dominant_emotion_label: {
    en: 'Dominant Emotion',
    hi: 'मुख्य भावना',
    te: 'ప్రధాన భావోద్వేగం',
  },
  tracks_played_label: {
    en: 'Tracks Played',
    hi: 'चले हुए ट्रैक',
    te: 'ప్లే చేసిన ట్రాక్‌లు',
  },
  completion_rate_label: {
    en: 'Completion Rate',
    hi: 'पूर्णता दर',
    te: 'పూర్తి చేసిన శాతం',
  },
  avg_session_length_label: {
    en: 'Avg Session Length',
    hi: 'औसत सत्र अवधि',
    te: 'సగటు సెషన్ సమయం',
  },
  mood_quote_title: {
    en: 'Mood Quote',
    hi: 'मूड उद्धरण',
    te: 'మూడ్ కోట్',
  },
  generated_for_mood: {
    en: 'Generated for mood: {{mood}} ({{model}})',
    hi: 'मूड के लिए जनरेट किया गया: {{mood}} ({{model}})',
    te: 'ఈ మూడ్ కోసం రూపొందించబడింది: {{mood}} ({{model}})',
  },
  top_emotion_frequency: {
    en: 'Top Emotion Frequency',
    hi: 'शीर्ष भावना आवृत्ति',
    te: 'అత్యధిక భావోద్వేగ తరచుదనం',
  },
  insight_warning: {
    en: 'AI insight generation is taking longer than expected. Analytics are still available.',
    hi: 'AI इनसाइट बनने में अपेक्षा से अधिक समय लग रहा है। विश्लेषण अभी भी उपलब्ध है।',
    te: 'AI విశ్లేషణ రూపొందేందుకు ఎక్కువ సమయం పడుతోంది. గణాంకాలు ఇంకా అందుబాటులో ఉన్నాయి.',
  },
  ai_emotion_engine: {
    en: 'AI Emotion Intelligence Engine',
    hi: 'AI भावना बुद्धिमत्ता इंजन',
    te: 'AI భావోద్వేగ ఇంటెలిజెన్స్ ఇంజిన్',
  },
  generated_with_model: {
    en: 'Generated with model: {{model}}',
    hi: 'मॉडल से जनरेट: {{model}}',
    te: 'ఈ మోడల్‌తో రూపొందించబడింది: {{model}}',
  },
  loading_analytics: {
    en: 'Loading analytics...',
    hi: 'विश्लेषण लोड हो रहा है...',
    te: 'విశ్లేషణ లోడ్ అవుతోంది...',
  },
  analytics_unavailable: {
    en: 'Analytics service unavailable right now.',
    hi: 'अभी विश्लेषण सेवा उपलब्ध नहीं है।',
    te: 'ప్రస్తుతం విశ్లేషణ సేవ అందుబాటులో లేదు.',
  },
  emotion_trends_title: {
    en: 'Emotion Trends',
    hi: 'भावना रुझान',
    te: 'భావోద్వేగ ధోరణులు',
  },
  emotion_trends_subtitle: {
    en: 'Listening and sentiment distribution over time.',
    hi: 'समय के साथ सुनने और भावनाओं का वितरण।',
    te: 'కాలక్రమంలో వినికిడి మరియు భావోద్వేగ పంపిణీ.',
  },
  dominant_emotion_mix: {
    en: 'Dominant Emotion Mix',
    hi: 'मुख्य भावनाओं का मिश्रण',
    te: 'ప్రధాన భావోద్వేగాల మిశ్రమం',
  },
  rating_distribution: {
    en: 'Rating Distribution',
    hi: 'रेटिंग वितरण',
    te: 'రేటింగ్ పంపిణీ',
  },
  live_emotion_detection: {
    en: 'Live Emotion Detection',
    hi: 'लाइव भावना पहचान',
    te: 'లైవ్ భావోద్వేగ గుర్తింపు',
  },
  camera_pipeline: {
    en: 'Camera pipeline with live mood detection and language-only recommendations.',
    hi: 'कैमरा पाइपलाइन: लाइव मूड पहचान और केवल भाषा-आधारित सिफारिशें।',
    te: 'కెమెరా పైప్‌లైన్: లైవ్ మూడ్ గుర్తింపు మరియు కేవలం భాష ఆధారిత సిఫార్సులు.',
  },
  start_live_detection: {
    en: 'Start Live Detection',
    hi: 'लाइव पहचान शुरू करें',
    te: 'లైవ్ గుర్తింపును ప్రారంభించండి',
  },
  stop_live_detection: {
    en: 'Stop Live Detection',
    hi: 'लाइव पहचान रोकें',
    te: 'లైవ్ గుర్తింపును ఆపండి',
  },
  latest_prediction: {
    en: 'Latest Prediction',
    hi: 'नवीनतम अनुमान',
    te: 'తాజా అంచనా',
  },
  emotion_label: {
    en: 'Emotion',
    hi: 'भावना',
    te: 'భావోద్వేగం',
  },
  confidence_label: {
    en: 'Confidence',
    hi: 'विश्वास',
    te: 'నమ్మకం',
  },
  detector_label: {
    en: 'Detector',
    hi: 'डिटेक्टर',
    te: 'డిటెక్టర్',
  },
  timestamp_label: {
    en: 'Timestamp',
    hi: 'समय',
    te: 'సమయం',
  },
  no_prediction_yet: {
    en: 'No prediction yet. Start detection to stream live inference.',
    hi: 'अभी कोई अनुमान नहीं। लाइव अनुमान के लिए पहचान शुरू करें।',
    te: 'ఇంకా అంచనా లేదు. లైవ్ అంచనాల కోసం గుర్తింపును ప్రారంభించండి.',
  },
  processing_frame: {
    en: 'Processing frame...',
    hi: 'फ्रेम संसाधित हो रहा है...',
    te: 'ఫ్రేమ్ ప్రాసెస్ అవుతోంది...',
  },
  realtime_recommendation_feed: {
    en: 'Realtime Recommendation Feed',
    hi: 'रीयलटाइम सिफारिश फ़ीड',
    te: 'రియల్‌టైమ్ సిఫార్సుల ఫీడ్',
  },
  no_recommendations_yet: {
    en: 'No recommendations yet. Detection will auto-generate fresh tracks.',
    hi: 'अभी सिफारिशें नहीं हैं। पहचान अपने आप नए ट्रैक देगी।',
    te: 'ఇంకా సిఫార్సులు లేవు. గుర్తింపు ఆటోమేటిక్‌గా కొత్త ట్రాక్‌లు ఇస్తుంది.',
  },
  detection_failed_toast: {
    en: 'Detection failed. Ensure face is visible and camera permission is enabled.',
    hi: 'पहचान विफल। चेहरा स्पष्ट रखें और कैमरा अनुमति चालू करें।',
    te: 'గుర్తింపు విఫలమైంది. ముఖం స్పష్టంగా ఉండాలి మరియు కెమెరా అనుమతి ఇవ్వాలి.',
  },
  adaptive_music_recommendations: {
    en: 'Language-Based Music Recommendations',
    hi: 'भाषा-आधारित संगीत सिफारिशें',
    te: 'భాష ఆధారిత సంగీత సిఫార్సులు',
  },
  recommendations_subtitle_language_only: {
    en: 'Tracks ranked using your selected language preference only.',
    hi: 'ट्रैक केवल आपकी चुनी हुई भाषा पसंद के आधार पर रैंक किए जाते हैं।',
    te: 'ట్రాక్‌లు మీ ఎంపిక చేసిన భాష ఆధారంగా మాత్రమే ర్యాంక్ చేయబడతాయి.',
  },
  refresh_list: {
    en: 'Refresh List',
    hi: 'सूची रीफ़्रेश करें',
    te: 'జాబితాను రిఫ్రెష్ చేయండి',
  },
  refreshing: {
    en: 'Refreshing...',
    hi: 'रीफ़्रेश हो रहा है...',
    te: 'రిఫ్రెష్ అవుతోంది...',
  },
  failed_fetch_recommendations_toast: {
    en: 'Failed to fetch recommendations',
    hi: 'सिफारिशें प्राप्त नहीं हो सकीं',
    te: 'సిఫార్సులు పొందలేకపోయాము',
  },
  choose_rating_first_toast: {
    en: 'Choose a rating first',
    hi: 'पहले रेटिंग चुनें',
    te: 'ముందు రేటింగ్ ఎంచుకోండి',
  },
  feedback_saved_toast: {
    en: 'Feedback saved',
    hi: 'फ़ीडबैक सहेजा गया',
    te: 'అభిప్రాయం సేవ్ చేయబడింది',
  },
  could_not_save_feedback_toast: {
    en: 'Could not save feedback',
    hi: 'फ़ीडबैक सहेजा नहीं जा सका',
    te: 'అభిప్రాయాన్ని సేవ్ చేయలేకపోయాము',
  },
  preview_unavailable_song: {
    en: 'Preview unavailable for this song.',
    hi: 'इस गीत का प्रीव्यू उपलब्ध नहीं है।',
    te: 'ఈ పాటకు ప్రివ్యూ అందుబాటులో లేదు.',
  },
  preview_unavailable_track: {
    en: 'Preview not available for this track.',
    hi: 'इस ट्रैक का प्रीव्यू उपलब्ध नहीं है।',
    te: 'ఈ ట్రాక్‌కు ప్రివ్యూ అందుబాటులో లేదు.',
  },
  ranking_score: {
    en: 'Ranking Score: {{value}}',
    hi: 'रैंकिंग स्कोर: {{value}}',
    te: 'ర్యాంకింగ్ స్కోర్: {{value}}',
  },
  score: {
    en: 'Score: {{value}}',
    hi: 'स्कोर: {{value}}',
    te: 'స్కోర్: {{value}}',
  },
  save_rating: {
    en: 'Save Rating',
    hi: 'रेटिंग सहेजें',
    te: 'ర్యేటింగ్ సేవ్ చేయండి',
  },
  feedback_loop_title: {
    en: 'Feedback Loop',
    hi: 'फ़ीडबैक चक्र',
    te: 'అభిప్రాయ చక్రం',
  },
  feedback_loop_subtitle: {
    en: 'Rate recommendations to improve future language-based ranking quality.',
    hi: 'भविष्य की भाषा-आधारित रैंकिंग सुधारने के लिए सिफारिशों को रेट करें।',
    te: 'భవిష్యత్ భాష ఆధారిత ర్యాంకింగ్ మెరుగుపరచడానికి సిఫార్సులకు రేటింగ్ ఇవ్వండి.',
  },
  track_id_placeholder: {
    en: 'Track ID',
    hi: 'ट्रैक आईडी',
    te: 'ట్రాక్ ఐడి',
  },
  rating_value: {
    en: 'Rating {{value}}',
    hi: 'रेटिंग {{value}}',
    te: 'రేటింగ్ {{value}}',
  },
  emotion_optional_placeholder: {
    en: 'Emotion (optional)',
    hi: 'भावना (वैकल्पिक)',
    te: 'భావోద్వేగం (ఐచ్చికం)',
  },
  comment_optional_placeholder: {
    en: 'Comment (optional)',
    hi: 'टिप्पणी (वैकल्पिक)',
    te: 'వ్యాఖ్య (ఐచ్చికం)',
  },
  submit_feedback: {
    en: 'Submit Feedback',
    hi: 'फ़ीडबैक भेजें',
    te: 'అభిప్రాయం పంపండి',
  },
  recent_ratings_title: {
    en: 'Your Recent Ratings',
    hi: 'आपकी हाल की रेटिंग',
    te: 'మీ తాజా రేటింగ్‌లు',
  },
  loading_feedback_history: {
    en: 'Loading feedback history...',
    hi: 'फ़ीडबैक इतिहास लोड हो रहा है...',
    te: 'అభిప్రాయ చరిత్ర లోడ్ అవుతోంది...',
  },
  no_feedback_submitted: {
    en: 'No feedback submitted yet.',
    hi: 'अभी तक कोई फ़ीडबैक जमा नहीं हुआ है।',
    te: 'ఇంకా ఎలాంటి అభిప్రాయం సమర్పించలేదు.',
  },
  could_not_load_feedback_history_toast: {
    en: 'Could not load feedback history',
    hi: 'फ़ीडबैक इतिहास लोड नहीं हो सका',
    te: 'అభిప్రాయ చరిత్రను లోడ్ చేయలేకపోయాము',
  },
  feedback_submitted_toast: {
    en: 'Feedback submitted',
    hi: 'फ़ीडबैक भेजा गया',
    te: 'అభిప్రాయం సమర్పించబడింది',
  },
  failed_submit_feedback_toast: {
    en: 'Failed to submit feedback',
    hi: 'फ़ीडबैक भेजने में विफल',
    te: 'అభిప్రాయం సమర్పణ విఫలమైంది',
  },
  table_track: {
    en: 'Track',
    hi: 'ट्रैक',
    te: 'ట్రాక్',
  },
  table_artist: {
    en: 'Artist',
    hi: 'कलाकार',
    te: 'కళాకారుడు',
  },
  table_rating: {
    en: 'Rating',
    hi: 'रेटिंग',
    te: 'ర్యేటింగ్',
  },
  table_emotion: {
    en: 'Emotion',
    hi: 'भावना',
    te: 'భావోద్వేగం',
  },
  table_updated: {
    en: 'Updated',
    hi: 'अपडेट',
    te: 'అప్డేట్',
  },
  unknown_genre: {
    en: 'Unknown genre',
    hi: 'अज्ञात शैली',
    te: 'తెలియని శైలి',
  },
  not_available: {
    en: 'N/A',
    hi: 'उपलब्ध नहीं',
    te: 'అందుబాటులో లేదు',
  },
  seconds_short: {
    en: 'sec',
    hi: 'सेकंड',
    te: 'సెకన్లు',
  },
  recommendation_reason_language: {
    en: 'Matches your selected language',
    hi: 'आपकी चुनी हुई भाषा से मेल खाता है',
    te: 'మీరు ఎంచుకున్న భాషకు సరిపోతుంది',
  },
  recommendation_reason_profile: {
    en: 'Aligned with your listening history',
    hi: 'आपके सुनने के इतिहास के अनुसार',
    te: 'మీ వినికిడి చరిత్రకు సరిపోతుంది',
  },
  recommendation_reason_similar_users: {
    en: 'Liked by listeners with similar taste',
    hi: 'समान पसंद वाले श्रोताओं को पसंद आया',
    te: 'ఇలాంటి అభిరుచి ఉన్న శ్రోతలకు నచ్చింది',
  },
  recommendation_reason_preview: {
    en: 'Includes preview playback',
    hi: 'प्रीव्यू प्लेबैक उपलब्ध',
    te: 'ప్రివ్యూ ప్లేబ్యాక్ అందుబాటులో ఉంది',
  },
  recommendation_reason_fallback: {
    en: 'Fresh track selected from language feed',
    hi: 'भाषा फ़ीड से चुना गया नया ट्रैक',
    te: 'భాష ఫీడ్ నుండి ఎంపిక చేసిన కొత్త ట్రాక్',
  },
} as const satisfies Dictionary

const emotionDictionary = {
  happy: { en: 'happy', hi: 'खुश', te: 'సంతోషం' },
  sad: { en: 'sad', hi: 'उदास', te: 'విషాదం' },
  neutral: { en: 'neutral', hi: 'सामान्य', te: 'సాధారణం' },
  angry: { en: 'angry', hi: 'गुस्सा', te: 'కోపం' },
  fear: { en: 'fear', hi: 'डर', te: 'భయం' },
  disgust: { en: 'disgust', hi: 'घृणा', te: 'అసహ్యం' },
  surprise: { en: 'surprise', hi: 'आश्चर्य', te: 'ఆశ్చర్యం' },
} as const

type TranslationKey = keyof typeof dictionary

interface LanguageContextValue {
  language: LanguageCode
  locale: string
  setLanguage: (lang: LanguageCode) => void
  t: (key: TranslationKey, vars?: Record<string, TranslationValue>) => string
  translateEmotion: (emotion: string | null | undefined) => string
}

const LanguageContext = createContext<LanguageContextValue | null>(null)

const supportedLanguages: LanguageCode[] = ['en', 'hi', 'te']

const localeMap: Record<LanguageCode, string> = {
  en: 'en-US',
  hi: 'hi-IN',
  te: 'te-IN',
}

function resolveLanguage(raw: string | null | undefined): LanguageCode | null {
  if (!raw) {
    return null
  }

  const normalized = raw.toLowerCase().trim()
  if (supportedLanguages.includes(normalized as LanguageCode)) {
    return normalized as LanguageCode
  }
  if (normalized.startsWith('hi')) {
    return 'hi'
  }
  if (normalized.startsWith('te')) {
    return 'te'
  }
  if (normalized.startsWith('en')) {
    return 'en'
  }
  return null
}

function detectInitialLanguage(): LanguageCode {
  const stored = resolveLanguage(localStorage.getItem('language'))
  if (stored) {
    return stored
  }

  const browserLanguages = Array.isArray(navigator.languages) ? navigator.languages : [navigator.language]
  for (const browserLanguage of browserLanguages) {
    const resolved = resolveLanguage(browserLanguage)
    if (resolved) {
      return resolved
    }
  }
  return 'en'
}

function formatTemplate(template: string, vars?: Record<string, TranslationValue>): string {
  if (!vars) {
    return template
  }
  return template.replace(/\{\{\s*([\w]+)\s*\}\}/g, (_, key: string) => {
    if (!(key in vars)) {
      return ''
    }
    return String(vars[key])
  })
}

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<LanguageCode>(() => detectInitialLanguage())

  const setLanguage = useCallback((lang: LanguageCode) => {
    setLanguageState(lang)
    localStorage.setItem('language', lang)
  }, [])

  const t = useCallback(
    (key: TranslationKey, vars?: Record<string, TranslationValue>) => {
      const localized = dictionary[key][language] ?? dictionary[key].en
      return formatTemplate(localized, vars)
    },
    [language],
  )

  const translateEmotion = useCallback(
    (emotion: string | null | undefined) => {
      const normalized = String(emotion ?? '').toLowerCase().trim()
      if (!normalized) {
        return t('not_available')
      }
      const mapped = emotionDictionary[normalized as keyof typeof emotionDictionary]
      if (!mapped) {
        return normalized
      }
      return mapped[language]
    },
    [language, t],
  )

  useEffect(() => {
    document.documentElement.lang = localeMap[language]
    document.title = t('document_title')
  }, [language, t])

  const value = useMemo(
    () => ({
      language,
      locale: localeMap[language],
      setLanguage,
      t,
      translateEmotion,
    }),
    [language, setLanguage, t, translateEmotion],
  )

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  const context = useContext(LanguageContext)
  if (!context) {
    throw new Error('useLanguage must be used inside LanguageProvider')
  }
  return context
}
