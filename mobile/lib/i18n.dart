/// Textes de l'application en français et en arabe (mêmes traductions que le site,
/// frontend/assets/i18n-ar.js, quand le texte existe déjà). À faire relire par un arabophone.
///
/// Usage : `tr('login')` ; avec une valeur : `tr('users_n', {'n': '3'})`.
library;

const Map<String, Map<String, String>> _t = {
  // Général
  'app_name': {'fr': 'EcoAlert TN', 'ar': 'EcoAlert TN'},
  'tagline': {'fr': "Coupures d'électricité et d'eau en Tunisie, en direct", 'ar': 'انقطاعات الكهرباء والماء في تونس مباشرة'},
  'retry': {'fr': 'Réessayer', 'ar': 'إعادة المحاولة'},
  'cancel': {'fr': 'Annuler', 'ar': 'إلغاء'},
  'close': {'fr': 'Fermer', 'ar': 'إغلاق'},
  'send': {'fr': 'Envoyer', 'ar': 'إرسال'},
  'language': {'fr': 'Langue', 'ar': 'اللغة'},
  'lang_other': {'fr': 'العربية', 'ar': 'Français'},
  'server_unreachable': {'fr': 'Serveur injoignable. Vérifiez votre connexion.', 'ar': 'تعذّر الاتصال بالخادم. تحقق من اتصالك.'},
  'session_expired': {'fr': 'Session expirée. Reconnectez-vous.', 'ar': 'انتهت الجلسة. أعد تسجيل الدخول.'},
  'error_n': {'fr': 'Erreur {n}', 'ar': 'خطأ {n}'},

  // Connexion
  'login': {'fr': 'Connexion', 'ar': 'تسجيل الدخول'},
  'sign_in': {'fr': 'Se connecter', 'ar': 'الدخول'},
  'logout': {'fr': 'Déconnexion', 'ar': 'تسجيل الخروج'},
  'delete_account': {'fr': 'Supprimer mon compte', 'ar': 'حذف حسابي'},
  'delete_account_info': {
    'fr': 'Votre nom, votre adresse e-mail et votre mot de passe seront effacés définitivement. '
        'Vos signalements restent utiles aux agents pour réparer, sans aucun lien avec vous.',
    'ar': 'سيتم حذف اسمك وبريدك الإلكتروني وكلمة المرور نهائيًا. تبقى بلاغاتك مفيدة للأعوان لإصلاح الأعطاب، دون أي صلة بك.',
  },
  'delete_account_confirm': {'fr': 'Supprimer définitivement', 'ar': 'حذف نهائي'},
  'delete_account_done': {'fr': 'Votre compte a été supprimé.', 'ar': 'تم حذف حسابك.'},
  'email': {'fr': 'E-mail', 'ar': 'البريد الإلكتروني'},
  'password': {'fr': 'Mot de passe', 'ar': 'كلمة المرور'},
  'full_name': {'fr': 'Nom complet', 'ar': 'الاسم الكامل'},
  'otp_code': {'fr': 'Code de double authentification', 'ar': 'رمز التحقق بخطوتين'},
  'otp_hint': {'fr': '6 chiffres', 'ar': '6 أرقام'},
  'register': {'fr': 'Créer un compte citoyen', 'ar': 'إنشاء حساب مواطن'},
  'have_account': {'fr': "J'ai déjà un compte", 'ar': 'لديّ حساب'},
  'forgot': {'fr': 'Mot de passe oublié ?', 'ar': 'نسيت كلمة المرور؟'},
  'forgot_help': {
    'fr': "Indiquez votre adresse : si un compte existe, vous recevrez un lien pour choisir un nouveau mot de passe.",
    'ar': 'أدخل عنوانك: إذا كان هناك حساب، ستتلقى رابطًا لاختيار كلمة مرور جديدة.'
  },
  'forgot_send': {'fr': 'Recevoir le lien', 'ar': 'تلقي الرابط'},
  'forgot_sent': {
    'fr': "Si un compte existe pour cette adresse, un e-mail vient d'être envoyé.",
    'ar': 'إذا كان هناك حساب بهذا العنوان، فقد أُرسل بريد إلكتروني الآن.'
  },
  'password_rule': {'fr': '8 caractères au moins, avec une lettre et un chiffre', 'ar': '8 أحرف على الأقل، بحرف ورقم'},
  'registered_verify': {
    'fr': 'Compte créé. Ouvrez le lien reçu par e-mail pour activer votre compte, puis connectez-vous.',
    'ar': 'تم إنشاء الحساب. افتح الرابط الذي وصلك عبر البريد لتفعيل حسابك، ثم سجّل الدخول.'
  },
  'resend_verification': {'fr': "Renvoyer l'e-mail de vérification", 'ar': 'إعادة إرسال بريد التحقق'},
  'pro_web_only': {
    'fr': "Agents STEG / SONEDE : l'espace professionnel reste sur le site pour l'instant.",
    'ar': 'أعوان الستاغ والصوناد: الفضاء المهني متوفر على الموقع حاليًا.'
  },
  'fill_fields': {'fr': 'Remplissez tous les champs.', 'ar': 'املأ كل الخانات.'},
  'privacy_note': {
    'fr': 'Votre position exacte n\'est jamais publiée : le public voit une zone approximative (≈ 500 m).',
    'ar': 'لا يُنشر موقعك الدقيق أبدًا: يرى العموم منطقة تقريبية (حوالي 500 م).'
  },

  // Navigation
  'tab_map': {'fr': 'Carte', 'ar': 'الخريطة'},
  'tab_list': {'fr': 'Incidents', 'ar': 'الحوادث'},
  'tab_mine': {'fr': 'Mes signalements', 'ar': 'بلاغاتي'},
  'tab_account': {'fr': 'Compte', 'ar': 'الحساب'},
  'report': {'fr': 'Signaler', 'ar': 'إبلاغ'},

  // Incidents
  'elec': {'fr': 'Électricité', 'ar': 'الكهرباء'},
  'water': {'fr': 'Eau', 'ar': 'الماء'},
  'all': {'fr': 'Tous', 'ar': 'الكل'},
  'src_official': {'fr': 'Annonce officielle', 'ar': 'إعلان رسمي'},
  'src_confirmed': {'fr': 'Confirmé', 'ar': 'مؤكَّد'},
  'src_citizen': {'fr': 'Signalé par des citoyens', 'ar': 'أبلغ عنه مواطنون'},
  'src_ai': {'fr': 'Prévision IA (non confirmée)', 'ar': 'توقع الذكاء الاصطناعي (غير مؤكد)'},
  'level': {'fr': 'Niveau', 'ar': 'المستوى'},
  'level_low': {'fr': 'Faible', 'ar': 'ضعيف'},
  'level_mid': {'fr': 'Modéré', 'ar': 'متوسط'},
  'level_high': {'fr': 'Élevé', 'ar': 'مرتفع'},
  'status': {'fr': 'Statut', 'ar': 'الحالة'},
  'st_reported': {'fr': 'Signalé', 'ar': 'تم الإبلاغ'},
  'st_verifying': {'fr': 'En vérification', 'ar': 'قيد التحقق'},
  'st_accepted': {'fr': 'Accepté', 'ar': 'مقبول'},
  'st_assigned': {'fr': 'Assigné', 'ar': 'مُسنَد'},
  'st_in_progress': {'fr': "En cours d'intervention", 'ar': 'التدخل جارٍ'},
  'st_resolved': {'fr': 'Résolu', 'ar': 'تم الحل'},
  'st_rejected': {'fr': 'Rejeté', 'ar': 'مرفوض'},
  'st_forecast': {'fr': 'Prévision expérimentale', 'ar': 'توقع تجريبي'},
  'eta': {'fr': 'Délai estimé', 'ar': 'المدة المقدَّرة'},
  'eta_at': {'fr': 'Fin prévue', 'ar': 'النهاية المتوقعة'},
  'people': {'fr': 'Personnes concernées', 'ar': 'الأشخاص المعنيون'},
  'delegation': {'fr': 'Délégation', 'ar': 'المعتمدية'},
  'published': {'fr': 'Publié', 'ar': 'نُشر'},
  'approx_position': {'fr': 'Position approximative (≈ 500 m, vie privée)', 'ar': 'موقع تقريبي (حوالي 500 م، لحماية الخصوصية)'},
  'not_confirmed': {'fr': "Information non confirmée par l'organisme.", 'ar': 'معلومة غير مؤكدة من المؤسسة.'},
  'ai_warning': {
    'fr': "Prévision expérimentale : ce n'est pas un événement réel ni confirmé.",
    'ar': 'توقع تجريبي: ليس حدثًا حقيقيًا ولا مؤكدًا.'
  },
  'no_incident': {'fr': 'Aucun incident en cours.', 'ar': 'لا توجد حوادث حاليًا.'},
  'ago_min': {'fr': 'il y a {n} min', 'ar': 'منذ {n} دقيقة'},
  'ago_h': {'fr': 'il y a {n} h', 'ar': 'منذ {n} ساعة'},
  'ago_d': {'fr': 'il y a {n} j', 'ar': 'منذ {n} يوم'},
  'now': {'fr': "à l'instant", 'ar': 'الآن'},
  'osm_credit': {'fr': '© les contributeurs OpenStreetMap', 'ar': '© مساهمو OpenStreetMap'},

  // Signalement
  'report_title': {'fr': 'Signaler un problème', 'ar': 'الإبلاغ عن مشكل'},
  'type': {'fr': 'Type', 'ar': 'النوع'},
  'type_elec': {'fr': "Coupure d'électricité", 'ar': 'انقطاع الكهرباء'},
  'type_water': {'fr': "Coupure d'eau", 'ar': 'انقطاع الماء'},
  'type_leak': {'fr': "Fuite d'eau", 'ar': 'تسرّب ماء'},
  'description': {'fr': 'Description', 'ar': 'الوصف'},
  'description_hint': {'fr': 'Que constatez-vous ? Depuis quand ?', 'ar': 'ماذا تلاحظ؟ منذ متى؟'},
  'position': {'fr': 'Position', 'ar': 'الموقع'},
  'use_gps': {'fr': 'Utiliser ma position', 'ar': 'استعمال موقعي'},
  'gps_locating': {'fr': 'Localisation…', 'ar': 'جارٍ تحديد الموقع…'},
  'gps_off': {'fr': 'Activez la localisation du téléphone.', 'ar': 'فعّل خدمة تحديد الموقع في الهاتف.'},
  'gps_denied': {'fr': "Autorisation de localisation refusée.", 'ar': 'تم رفض إذن تحديد الموقع.'},
  'gps_outside': {'fr': 'Cette position est hors de la Tunisie.', 'ar': 'هذا الموقع خارج تونس.'},
  'gps_accuracy': {'fr': 'Précision ≈ {n} m', 'ar': 'الدقة حوالي {n} م'},
  'pick_on_map': {'fr': 'Ou touchez la carte pour placer le point.', 'ar': 'أو المس الخريطة لتحديد النقطة.'},
  'no_position': {'fr': "Choisissez d'abord une position.", 'ar': 'اختر موقعًا أولًا.'},
  'photo_optional': {'fr': 'Photo (facultative)', 'ar': 'صورة (اختيارية)'},
  'take_photo': {'fr': 'Prendre une photo', 'ar': 'التقاط صورة'},
  'choose_photo': {'fr': 'Choisir dans la galerie', 'ar': 'اختيار من المعرض'},
  'remove_photo': {'fr': 'Retirer la photo', 'ar': 'إزالة الصورة'},
  'photo_note': {
    'fr': "Vue seulement par les agents de l'organisme. La position GPS cachée dans la photo est supprimée.",
    'ar': 'لا يراها إلا أعوان المؤسسة. يتم حذف الموقع الجغرافي المخفي في الصورة.'
  },
  'report_sent': {'fr': "Signalement enregistré. Il reste « non confirmé » jusqu'à vérification.", 'ar': 'تم تسجيل البلاغ. يبقى «غير مؤكد» إلى حين التحقق.'},
  'report_merged': {
    'fr': 'Votre signalement a été ajouté à un incident déjà signalé à proximité.',
    'ar': 'تمت إضافة بلاغك إلى حادث مُبلَّغ عنه بالقرب منك.'
  },
  'photo_failed': {'fr': "Signalement enregistré, mais la photo n'a pas pu être envoyée : {n}", 'ar': 'تم تسجيل البلاغ، لكن تعذّر إرسال الصورة: {n}'},
  'me_too': {'fr': 'Moi aussi, je suis concerné', 'ar': 'أنا أيضًا معنيّ'},
  'me_too_help': {
    'fr': "Confirme cet incident sans créer de doublon. Votre position n'est pas envoyée.",
    'ar': 'يؤكد هذا الحادث دون إنشاء بلاغ مكرر. لا يتم إرسال موقعك.'
  },
  'me_too_done': {'fr': 'Merci : votre confirmation a été ajoutée.', 'ar': 'شكرًا: تمت إضافة تأكيدك.'},
  'me_too_already': {'fr': 'Vous aviez déjà confirmé cet incident.', 'ar': 'سبق أن أكدت هذا الحادث.'},

  // Suivi
  'mine_empty': {'fr': "Vous n'avez encore rien signalé.", 'ar': 'لم تبلّغ عن أي شيء بعد.'},
  'follow': {'fr': 'Suivi de mon signalement', 'ar': 'متابعة بلاغي'},
  'messages': {'fr': 'Messages', 'ar': 'الرسائل'},
  'photos': {'fr': 'Photos', 'ar': 'الصور'},
  'add_info': {'fr': "Ajouter une information pour l'organisme", 'ar': 'أضف معلومة للمؤسسة'},
  'add_photo': {'fr': 'Ajouter une photo', 'ar': 'إضافة صورة'},
  'message_sent': {'fr': "Message envoyé à l'organisme.", 'ar': 'تم إرسال الرسالة إلى المؤسسة.'},
  'photo_sent': {'fr': "Photo envoyée à l'organisme.", 'ar': 'تم إرسال الصورة إلى المؤسسة.'},
  'citizen': {'fr': 'Citoyen', 'ar': 'مواطن'},
  'notifications': {'fr': 'Notifications', 'ar': 'الإشعارات'},
  'notifs_empty': {'fr': 'Aucune notification pour le moment.', 'ar': 'لا توجد إشعارات حاليًا.'},
  'mark_all_read': {'fr': 'Tout marquer comme lu', 'ar': 'تعليم الكل كمقروء'},
  'account_role_citizen': {'fr': 'Compte citoyen', 'ar': 'حساب مواطن'},
  // Espace agent (STEG, SONEDE, administrateur) et anomalies
  'agent_space': {'fr': "Espace agent", 'ar': "فضاء العون"},
  'role_steg': {'fr': "Agent STEG", 'ar': "عون الستاغ"},
  'role_sonede': {'fr': "Agent SONEDE", 'ar': "عون الصوناد"},
  'role_admin': {'fr': "Administrateur", 'ar': "المشرف"},
  'tab_incidents': {'fr': "Incidents", 'ar': "الحوادث"},
  'tab_anomalies': {'fr': "Anomalies", 'ar': "حالات غير عادية"},
  'f_todo': {'fr': "À traiter", 'ar': "للمعالجة"},
  'f_doing': {'fr': "En cours", 'ar': "قيد المعالجة"},
  'f_done': {'fr': "Résolus", 'ar': "محلولة"},
  'f_rejected': {'fr': "Rejetés", 'ar': "مرفوضة"},
  'f_all': {'fr': "Tous", 'ar': "الكل"},
  'perimeter': {'fr': "Périmètre", 'ar': "النطاق"},
  'all_tunisia': {'fr': "Toute la Tunisie", 'ar': "كامل تونس"},
  'matricule': {'fr': "Matricule", 'ar': "المعرّف المهني"},
  'go_verifying': {'fr': "Passer en vérification", 'ar': "تحويل إلى التحقق"},
  'go_accepted': {'fr': "Accepter", 'ar': "قبول"},
  'go_unassign': {'fr': "Retirer l'assignation", 'ar': "إلغاء التكليف"},
  'go_assigned': {'fr': "Assigner", 'ar': "تكليف"},
  'go_back_assigned': {'fr': "Revenir à « Assigné »", 'ar': "الرجوع إلى «مكلَّف»"},
  'go_in_progress': {'fr': "Démarrer l'intervention", 'ar': "بدء التدخل"},
  'go_reopen': {'fr': "Rouvrir", 'ar': "إعادة الفتح"},
  'go_resolved': {'fr': "Marquer résolu", 'ar': "تعليم كمحلول"},
  'go_rejected': {'fr': "Rejeter", 'ar': "رفض"},
  'go_reported': {'fr': "Rouvrir le signalement", 'ar': "إعادة فتح البلاغ"},
  'note_resolved': {'fr': "Compte rendu de la réparation (visible du citoyen)", 'ar': "تقرير الإصلاح (يراه المواطن)"},
  'note_rejected': {'fr': "Motif du rejet (visible du citoyen)", 'ar': "سبب الرفض (يراه المواطن)"},
  'note_reopen': {'fr': "Raison de la réouverture", 'ar': "سبب إعادة الفتح"},
  'note_optional': {'fr': "Note (facultative)", 'ar': "ملاحظة (اختيارية)"},
  'note_min': {'fr': "5 caractères au moins", 'ar': "5 أحرف على الأقل"},
  'confirm': {'fr': "Confirmer", 'ar': "تأكيد"},
  'state_changed': {'fr': "État mis à jour", 'ar': "تم تحديث الحالة"},
  'intervention': {'fr': "Intervention", 'ar': "التدخل"},
  'no_intervention': {'fr': "Aucune intervention pour le moment.", 'ar': "لا يوجد تدخل حاليًا."},
  'create_intervention': {'fr': "Créer une intervention", 'ar': "إنشاء تدخل"},
  'team': {'fr': "Équipe", 'ar': "الفريق"},
  'no_team': {'fr': "Aucune équipe active : créez-en une depuis l'espace agent du site.", 'ar': "لا يوجد فريق نشط: أنشئ فريقًا من فضاء العون في الموقع."},
  'planned_end': {'fr': "Fin prévue (facultatif)", 'ar': "النهاية المتوقعة (اختياري)"},
  'choose_date': {'fr': "Choisir la date", 'ar': "اختيار التاريخ"},
  'intervention_created': {'fr': "Intervention créée", 'ar': "تم إنشاء التدخل"},
  'iv_planned': {'fr': "Planifiée", 'ar': "مخطط لها"},
  'iv_in_progress': {'fr': "En cours", 'ar': "جارية"},
  'iv_done': {'fr': "Terminée", 'ar': "منتهية"},
  'iv_cancelled': {'fr': "Annulée", 'ar': "ملغاة"},
  'lead': {'fr': "Responsable", 'ar': "المسؤول"},
  'report_text': {'fr': "Compte rendu", 'ar': "التقرير"},
  'history': {'fr': "Historique", 'ar': "السجل"},
  'internal_note': {'fr': "Note interne (agents seulement)", 'ar': "ملاحظة داخلية (للأعوان فقط)"},
  'public_message': {'fr': "Visible par les citoyens concernés", 'ar': "مرئي للمواطنين المعنيين"},
  'internal': {'fr': "Interne", 'ar': "داخلي"},
  'photo_for_citizens': {'fr': "Montrer les photos aux citoyens concernés", 'ar': "إظهار الصور للمواطنين المعنيين"},
  'exact_position': {'fr': "Position exacte", 'ar': "الموقع الدقيق"},
  'agent_empty': {'fr': "Rien dans cette catégorie.", 'ar': "لا شيء في هذه الفئة."},
  'anomalies_empty': {'fr': "Aucune anomalie détectée dans votre périmètre.", 'ar': "لم تُرصد أي حالة غير عادية في نطاقك."},
  'surge_waiting': {'fr': "Règle « Hausse inhabituelle » en attente : il faut au moins 4 semaines d'historique ({n} jours actuellement).", 'ar': "قاعدة «ارتفاع غير عادي» في الانتظار: يلزم سجل لا يقل عن 4 أسابيع ({n} يومًا حاليًا)."},
  'ano_surge': {'fr': "Hausse inhabituelle", 'ar': "ارتفاع غير عادي"},
  'ano_repeat': {'fr': "Pannes répétées", 'ar': "أعطاب متكررة"},
  'ano_cluster': {'fr': "Regroupement de signalements", 'ar': "تجمّع البلاغات"},
  'ano_rejections': {'fr': "Taux de rejet élevé", 'ar': "نسبة رفض مرتفعة"},
  'ano_surge_text': {'fr': "{n} incidents en 7 jours à {gov}, contre {b} par semaine en moyenne avant. Probabilité de hasard : {p} %.", 'ar': "{n} حوادث خلال 7 أيام في {gov}، مقابل {b} أسبوعيًا في المتوسط قبل ذلك. احتمال الصدفة: {p} %."},
  'ano_repeat_text': {'fr': "{n} incidents en 30 jours dans la délégation {d} ({gov}) : vérifier le réseau local.", 'ar': "{n} حوادث خلال 30 يومًا في معتمدية {d} ({gov}): يجب التحقق من الشبكة المحلية."},
  'ano_cluster_text': {'fr': "{n} signalements ouverts à moins de 1 km les uns des autres en 24 h ({where}) : sans doute une même panne.", 'ar': "{n} بلاغات مفتوحة تفصل بينها أقل من 1 كم خلال 24 ساعة ({where}): على الأرجح عطب واحد."},
  'ano_rejections_text': {'fr': "{n} signalements rejetés sur {total} en 30 jours ({gov}).", 'ar': "{n} بلاغات مرفوضة من أصل {total} خلال 30 يومًا ({gov})."},
  'rules': {'fr': "Règles de détection", 'ar': "قواعد الرصد"},
  'open_incident': {'fr': "Ouvrir l'incident", 'ar': "فتح الحادث"},
  'change': {'fr': "Modification", 'ar': "تعديل"},
  'rule_surge': {'fr': "Incidents des 7 derniers jours comparés à la moyenne des 8 semaines précédentes, par gouvernorat et réseau. Alerte si au moins 3 incidents et probabilité de hasard inférieure à 1 % (loi de Poisson).", 'ar': "حوادث الأيام السبعة الأخيرة مقارنة بمتوسط الأسابيع الثمانية السابقة، حسب الولاية والشبكة. تنبيه إذا بلغت 3 حوادث على الأقل وكان احتمال الصدفة أقل من 1 % (قانون بواسون)."},
  'rule_repeat': {'fr': "Au moins 3 incidents du même réseau dans la même délégation en 30 jours.", 'ar': "3 حوادث على الأقل في نفس الشبكة ونفس المعتمدية خلال 30 يومًا."},
  'rule_cluster': {'fr': "Au moins 3 signalements citoyens ouverts à moins de 1 km les uns des autres en 24 heures.", 'ar': "3 بلاغات مواطنين مفتوحة على الأقل، تفصل بينها أقل من 1 كم، خلال 24 ساعة."},
  'rule_rejections': {'fr': "Au moins 5 signalements citoyens en 30 jours dans un gouvernorat, dont 50 % ou plus rejetés.", 'ar': "5 بلاغات مواطنين على الأقل خلال 30 يومًا في ولاية، رُفض 50 % منها أو أكثر."},
  'beta_notice': {
    'fr': 'Version bêta privée : distribuée hors Google Play, réservée aux testeurs.',
    'ar': 'نسخة تجريبية خاصة: توزَّع خارج Google Play، مخصصة للمختبِرين.'
  },
};

String currentLang = 'fr';

String tr(String key, [Map<String, String>? vars]) {
  var s = _t[key]?[currentLang] ?? _t[key]?['fr'] ?? key;
  vars?.forEach((k, v) => s = s.replaceAll('{$k}', v));
  return s;
}

/// Toutes les clés existent dans les deux langues (vérifié par un test).
Iterable<String> missingTranslations() =>
    _t.entries.where((e) => (e.value['fr'] ?? '').isEmpty || (e.value['ar'] ?? '').isEmpty).map((e) => e.key);

/// Messages d'erreur du serveur (en français) → arabe, pour les plus fréquents.
const Map<String, String> serverMessagesAr = {
  'E-mail ou mot de passe incorrect': 'البريد الإلكتروني أو كلمة المرور غير صحيحة',
  'Un compte existe déjà avec cet e-mail': 'يوجد حساب بهذا البريد الإلكتروني',
  'Trop de tentatives. Patientez une minute.': 'محاولات كثيرة. انتظر دقيقة.',
  "Trop d'échecs pour ce compte. Réessayez dans 15 minutes.": 'محاولات فاشلة كثيرة لهذا الحساب. أعد المحاولة بعد 15 دقيقة.',
  "Ce compte est suspendu. Contactez l'administrateur.": 'هذا الحساب موقوف. اتصل بالمشرف.',
  "Votre compte est en attente de validation par l'administrateur.": 'حسابك في انتظار مصادقة المشرف.',
  'Trop de créations de compte. Réessayez plus tard.': 'إنشاء حسابات كثيرة. أعد المحاولة لاحقًا.',
  'Saisissez le code à 6 chiffres de votre application d\'authentification.': 'أدخل الرمز المكوّن من 6 أرقام من تطبيق المصادقة.',
  'Code de double authentification incorrect.': 'رمز التحقق بخطوتين غير صحيح.',
  'Trop de signalements. Réessayez plus tard.': 'بلاغات كثيرة. أعد المحاولة لاحقًا.',
  'Trop de photos envoyées. Réessayez plus tard.': 'تم إرسال صور كثيرة. أعد المحاولة لاحقًا.',
  'Session expirée. Reconnectez-vous.': 'انتهت الجلسة. أعد تسجيل الدخول.',
  'Mot de passe incorrect.': 'كلمة المرور غير صحيحة.',
  "Les comptes d'agent ou d'administrateur sont supprimés par l'administrateur : contactez-le.":
      'حسابات الأعوان والمشرف يحذفها المشرف: اتصل به.',
  'Photo trop lourde (8 Mo au maximum)': 'الصورة كبيرة جدًا (8 ميغابايت كحد أقصى)',
  'Cet incident est clos : faites un nouveau signalement si le problème continue':
      'هذا الحادث مغلق: قدّم بلاغًا جديدًا إذا استمر المشكل',
  "Cet incident n'est plus ouvert : faites un nouveau signalement si le problème continue":
      'هذا الحادث لم يعد مفتوحًا: قدّم بلاغًا جديدًا إذا استمر المشكل',
};

String serverMessage(String fr) => currentLang == 'ar' ? (serverMessagesAr[fr] ?? fr) : fr;
