# Backend function reference — 2026-11-30

Generated from the current Python AST. Signatures and line numbers describe actual source; this index does not claim every branch was tested. See TEST_REPORT.md for verification and FLOWCHART_GUIDE.md for conceptual workflows.

## app/__init__.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [create_app](C:/Users/Ken/Desktop/unisync/app/__init__.py:7) | 7–78 | `test_config=None` |  |
| [security](C:/Users/Ken/Desktop/unisync/app/__init__.py:36) | 36–55 | `` |  |
| [context](C:/Users/Ken/Desktop/unisync/app/__init__.py:61) | 61–62 | `` |  |
| [headers](C:/Users/Ken/Desktop/unisync/app/__init__.py:64) | 64–70 | `response` |  |
| [error](C:/Users/Ken/Desktop/unisync/app/__init__.py:75) | 75–77 | `exc` |  |

## app/algorithms/core.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [number](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:4) | 4–7 | `value, minimum=0, maximum=100000000` |  |
| [weighted_grade](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:9) | 9–13 | `items` |  |
| [target_score](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:15) | 15–17 | `target, earned, remaining_weight` |  |
| [budget](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:19) | 19–23 | `allowance, expenses, days` |  |
| [urgency](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:25) | 25–27 | `due, today=None` |  |
| [priority](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:29) | 29–30 | `task, today=None` |  |
| [overlaps](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:32) | 32–32 | `a, b` |  |
| [conflicts](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:33) | 33–34 | `items` |  |
| [allocate](C:/Users/Ken/Desktop/unisync/app/algorithms/core.py:36) | 36–54 | `tasks, schedules, start, daily_hours=2` |  |

## app/database.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [__init__](C:/Users/Ken/Desktop/unisync/app/database.py:38) | 38–42 | `self, path` |  |
| [connect](C:/Users/Ken/Desktop/unisync/app/database.py:45) | 45–56 | `self` |  |
| [profile](C:/Users/Ken/Desktop/unisync/app/database.py:58) | 58–61 | `self, uid` |  |
| [save_profile](C:/Users/Ken/Desktop/unisync/app/database.py:63) | 63–70 | `self, uid, data` |  |
| [list](C:/Users/Ken/Desktop/unisync/app/database.py:72) | 72–75 | `self, uid, collection` |  |
| [add](C:/Users/Ken/Desktop/unisync/app/database.py:77) | 77–81 | `self, uid, collection, data` |  |
| [delete](C:/Users/Ken/Desktop/unisync/app/database.py:83) | 83–85 | `self, uid, collection, identifier` |  |
| [atomic_v2](C:/Users/Ken/Desktop/unisync/app/database.py:87) | 87–114 | `self, uid, change, profile_update=None, upload_id=None` |  |
| [import_firebase_user](C:/Users/Ken/Desktop/unisync/app/database.py:116) | 116–133 | `self, source, uid` | Read legacy data once. Never overwrite an account already migrated. |

## app/routes/api.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [records](C:/Users/Ken/Desktop/unisync/app/routes/api.py:11) | 11–20 | `kind` |  |
| [delete](C:/Users/Ken/Desktop/unisync/app/routes/api.py:23) | 23–26 | `kind, identifier` |  |
| [settings](C:/Users/Ken/Desktop/unisync/app/routes/api.py:29) | 29–37 | `` |  |
| [approve](C:/Users/Ken/Desktop/unisync/app/routes/api.py:40) | 40–53 | `` |  |
| [save](C:/Users/Ken/Desktop/unisync/app/routes/api.py:45) | 45–52 | `state` |  |
| [complete_task](C:/Users/Ken/Desktop/unisync/app/routes/api.py:57) | 57–67 | `identifier` |  |
| [change](C:/Users/Ken/Desktop/unisync/app/routes/api.py:61) | 61–66 | `state` |  |

## app/routes/auth.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [start_session](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:12) | 12–23 | `uid, profile` |  |
| [rate_limit](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:25) | 25–38 | `` |  |
| [page](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:41) | 41–44 | `mode` |  |
| [password_login](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:47) | 47–63 | `` |  |
| [session_login](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:66) | 66–126 | `` |  |
| [mark](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:73) | 73–76 | `name` |  |
| [logout](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:129) | 129–133 | `` |  |
| [google_auth_helper](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:136) | 136–154 | `helper_path` | Same-origin Firebase auth helper proxy, as documented for redirect sign-in. |
| [register](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:157) | 157–185 | `` |  |
| [reset_request](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:188) | 188–214 | `` |  |
| [reset_password](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:217) | 217–240 | `` |  |
| [migration_page](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:243) | 243–246 | `` |  |
| [migrate_account](C:/Users/Ken/Desktop/unisync/app/routes/auth.py:249) | 249–252 | `` |  |

## app/routes/onboarding.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [directory](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:11) | 11–12 | `` |  |
| [schedule_valid](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:14) | 14–29 | `profile` |  |
| [get_onboarding_step](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:31) | 31–48 | `profile` |  |
| [require_step](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:50) | 50–52 | `step` |  |
| [fields_error](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:55) | 55–56 | `exc` |  |
| [value_error](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:59) | 59–60 | `exc` |  |
| [onboarding](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:64) | 64–135 | `` |  |
| [search_schools](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:139) | 139–171 | `` |  |
| [get_campuses](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:175) | 175–177 | `` |  |
| [correction_request](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:181) | 181–187 | `` |  |
| [extract_schedule](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:191) | 191–217 | `` |  |
| [draft](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:221) | 221–224 | `` |  |
| [save_schedule](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:228) | 228–288 | `` |  |
| [save](C:/Users/Ken/Desktop/unisync/app/routes/onboarding.py:274) | 274–286 | `state` |  |

## app/routes/public.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [landing](C:/Users/Ken/Desktop/unisync/app/routes/public.py:5) | 5–7 | `` |  |
| [legal](C:/Users/Ken/Desktop/unisync/app/routes/public.py:9) | 9–9 | `page` |  |
| [worker](C:/Users/Ken/Desktop/unisync/app/routes/public.py:11) | 11–14 | `` |  |

## app/routes/v2.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [invalid](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:15) | 15–17 | `exc` |  |
| [state](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:21) | 21–21 | `` |  |
| [mutate](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:25) | 25–104 | `action` |  |
| [change](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:27) | 27–103 | `state` |  |
| [extract_document](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:108) | 108–125 | `` |  |
| [save_receipt](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:119) | 119–122 | `state` |  |
| [parse_manual](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:129) | 129–136 | `` |  |
| [attachment](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:140) | 140–143 | `key` |  |
| [export](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:147) | 147–149 | `` |  |
| [request_deletion](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:153) | 153–158 | `` |  |
| [grade_target](C:/Users/Ken/Desktop/unisync/app/routes/v2.py:163) | 163–171 | `` |  |

## app/routes/workspace.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [index](C:/Users/Ken/Desktop/unisync/app/routes/workspace.py:11) | 11–52 | `module='overview'` |  |

## app/school_directory.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [resolve_satellite_branch](C:/Users/Ken/Desktop/unisync/app/school_directory.py:24) | 24–54 | `school_id: str=None, school_name: str=None` | Resolves satellite branch school ID or school name to (parent_school_id, campus_id). |
| [load_directory](C:/Users/Ken/Desktop/unisync/app/school_directory.py:56) | 56–103 | `store, dataset_path=None` |  |

## app/services/ai_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [explain](C:/Users/Ken/Desktop/unisync/app/services/ai_service.py:5) | 5–5 | `self, authorized_context: dict` |  |
| [explain](C:/Users/Ken/Desktop/unisync/app/services/ai_service.py:8) | 8–14 | `self, authorized_context: dict` |  |

## app/services/attachment_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [folder](C:/Users/Ken/Desktop/unisync/app/services/attachment_service.py:6) | 6–9 | `uid` |  |
| [save](C:/Users/Ken/Desktop/unisync/app/services/attachment_service.py:11) | 11–15 | `uid, identifier, content` |  |
| [read](C:/Users/Ken/Desktop/unisync/app/services/attachment_service.py:17) | 17–21 | `uid, identifier` |  |

## app/services/auth_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [store](C:/Users/Ken/Desktop/unisync/app/services/auth_service.py:4) | 4–4 | `` |  |
| [verify_session](C:/Users/Ken/Desktop/unisync/app/services/auth_service.py:5) | 5–12 | `cookie` |  |
| [login_required](C:/Users/Ken/Desktop/unisync/app/services/auth_service.py:14) | 14–28 | `fn` |  |
| [wrapped](C:/Users/Ken/Desktop/unisync/app/services/auth_service.py:16) | 16–27 | `*args, **kwargs` |  |
| [destination](C:/Users/Ken/Desktop/unisync/app/services/auth_service.py:30) | 30–32 | `` |  |

## app/services/calendar_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [format_time_12h](C:/Users/Ken/Desktop/unisync/app/services/calendar_service.py:61) | 61–77 | `val: str` | Formats 24h 'HH:MM' string to 12h format: '9 am', '11 am', '1:30 pm'. |
| [format_time_range](C:/Users/Ken/Desktop/unisync/app/services/calendar_service.py:80) | 80–84 | `start_val: str, end_val: str` | Formats start and end times into '9 am - 11 am' or '11 am - 2 pm'. |
| [parse_mins](C:/Users/Ken/Desktop/unisync/app/services/calendar_service.py:87) | 87–95 | `val: str` | Converts 'HH:MM' to minutes past midnight. |
| [prepare_calendar_grid](C:/Users/Ken/Desktop/unisync/app/services/calendar_service.py:98) | 98–214 | `meetings: list, subjects_list: list, start_hour: int=7, end_hour: int=20, hour_height: int=64, today_day: str=None` | Transforms raw class meetings and subjects into a visual weekly timetable grid. |

## app/services/commute_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [departure](C:/Users/Ken/Desktop/unisync/app/services/commute_service.py:9) | 9–16 | `class_date, start_time, zone, minutes, buffer` |  |
| [next_classes](C:/Users/Ken/Desktop/unisync/app/services/commute_service.py:18) | 18–30 | `state, now` |  |
| [save_route](C:/Users/Ken/Desktop/unisync/app/services/commute_service.py:32) | 32–38 | `state, data` |  |
| [estimate](C:/Users/Ken/Desktop/unisync/app/services/commute_service.py:40) | 40–46 | `state, data` |  |

## app/services/document_extraction_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [__init__](C:/Users/Ken/Desktop/unisync/app/services/document_extraction_service.py:14) | 14–17 | `self, message: str, code: str='EXTRACTION_ERROR'` |  |
| [run_local_ocr](C:/Users/Ken/Desktop/unisync/app/services/document_extraction_service.py:19) | 19–53 | `image` | Execute local OCR using RapidOCR (ONNX) or pytesseract fallback. |
| [extract](C:/Users/Ken/Desktop/unisync/app/services/document_extraction_service.py:55) | 55–165 | `content: bytes, filename: str` |  |

## app/services/finance_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [money](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:9) | 9–13 | `value, signed=False` |  |
| [save_account](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:15) | 15–20 | `state, data` |  |
| [balances](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:22) | 22–30 | `state` |  |
| [post_transaction](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:32) | 32–79 | `state, data` |  |
| [save_budget](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:81) | 81–87 | `state, data` |  |
| [overview](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:89) | 89–117 | `state, today=None` |  |
| [revise_transaction](C:/Users/Ken/Desktop/unisync/app/services/finance_service.py:120) | 120–163 | `state, data` | Correct a ledger entry atomically; keep its ID and audit history. |

## app/services/firebase_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [__init__](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:3) | 3–5 | `self, config` |  |
| [db](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:6) | 6–14 | `self` |  |
| [user](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:15) | 15–16 | `self, uid` |  |
| [profile](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:17) | 17–17 | `self, uid` |  |
| [save_profile](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:18) | 18–18 | `self, uid, data` |  |
| [list](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:19) | 19–20 | `self, uid, collection` |  |
| [add](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:21) | 21–24 | `self, uid, collection, data` |  |
| [delete](C:/Users/Ken/Desktop/unisync/app/services/firebase_service.py:25) | 25–25 | `self, uid, collection, identifier` |  |

## app/services/planning_engine.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [recommend](C:/Users/Ken/Desktop/unisync/app/services/planning_engine.py:5) | 5–10 | `profile, tasks, schedules, transactions, today=None` |  |

## app/services/receipt_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [parse_receipt](C:/Users/Ken/Desktop/unisync/app/services/receipt_service.py:5) | 5–23 | `text` |  |
| [link_existing](C:/Users/Ken/Desktop/unisync/app/services/receipt_service.py:25) | 25–30 | `state, receipt_id, transaction_id` |  |

## app/services/schedule_import_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [normalize_time](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:31) | 31–42 | `value: str` |  |
| [normalize_time_pair](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:44) | 44–94 | `t1: str, t2: str` | Normalizes start and end times, handling missing AM/PM context. |
| [extract_days_from_line](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:96) | 96–134 | `line: str` | Identifies days or multi-day combinations from schedule text. |
| [line_parser](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:136) | 136–230 | `text: str` |  |
| [clean_cell](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:239) | 239–246 | `val` |  |
| [is_continuation](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:248) | 248–250 | `val` |  |
| [parse_time_interval](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:252) | 252–281 | `val` |  |
| [to_24h](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:266) | 266–277 | `t` |  |
| [parse_timetable_matrix](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:283) | 283–452 | `raw_rows: list` |  |
| [is_timetable_matrix](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:454) | 454–462 | `tables: list=None, text: str=''` |  |
| [parse](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:466) | 466–501 | `text: str, parser: str='generic-lines', tables: list=None` |  |
| [confirm](C:/Users/Ken/Desktop/unisync/app/services/schedule_import_service.py:503) | 503–537 | `state: dict, data: dict` |  |

## app/services/schema_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [slug](C:/Users/Ken/Desktop/unisync/app/services/schema_service.py:10) | 10–10 | `name` |  |
| [cents](C:/Users/Ken/Desktop/unisync/app/services/schema_service.py:11) | 11–11 | `value` |  |
| [normalize](C:/Users/Ken/Desktop/unisync/app/services/schema_service.py:12) | 12–37 | `raw: dict` |  |

## app/services/subject_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [string](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:7) | 7–10 | `data, key, required=False, limit=160` |  |
| [iso](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:12) | 12–15 | `value, optional=True` |  |
| [color](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:17) | 17–19 | `value` |  |
| [validate_subject](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:21) | 21–22 | `data` |  |
| [validate_session](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:24) | 24–32 | `data, subject_id` |  |
| [conflict](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:34) | 34–35 | `a, b` |  |
| [save_class](C:/Users/Ken/Desktop/unisync/app/services/subject_service.py:37) | 37–55 | `state, data` |  |

## app/services/task_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [save_category](C:/Users/Ken/Desktop/unisync/app/services/task_service.py:6) | 6–13 | `state, data, kind='taskCategories'` |  |
| [archive_category](C:/Users/Ken/Desktop/unisync/app/services/task_service.py:15) | 15–23 | `state, data, kind='taskCategories'` |  |
| [save_task](C:/Users/Ken/Desktop/unisync/app/services/task_service.py:25) | 25–61 | `state, data` |  |
| [ranking](C:/Users/Ken/Desktop/unisync/app/services/task_service.py:63) | 63–71 | `task, state, today=None, available_hours=2` |  |
| [recur_task](C:/Users/Ken/Desktop/unisync/app/services/task_service.py:73) | 73–85 | `state, key` |  |

## app/services/v2_store.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [now](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:8) | 8–9 | `` |  |
| [identifier](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:11) | 11–16 | `value=None` |  |
| [stamp](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:18) | 18–19 | `data: dict, old=None` |  |
| [read_state](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:21) | 21–23 | `store, uid: str` |  |
| [atomic](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:25) | 25–46 | `store, uid: str, change` | Serialize against the root revision; query reads and changes share one transaction. |
| [execute](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:32) | 32–45 | `tx` |  |
| [get_active](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:48) | 48–51 | `state: dict, kind: str, key: str` |  |
| [digest](C:/Users/Ken/Desktop/unisync/app/services/v2_store.py:53) | 53–53 | `data: str` |  |

## app/services/workspace_service.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [presentation](C:/Users/Ken/Desktop/unisync/app/services/workspace_service.py:8) | 8–45 | `state, profile, today=None` |  |

## app/utils/validators.py

| Function | Lines | Parameters | Source docstring |
|---|---|---|---|
| [text](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:4) | 4–7 | `data, key, required=True` |  |
| [record](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:9) | 9–25 | `kind, data` |  |
| [json_object](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:28) | 28–32 | `` |  |
| [__init__](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:35) | 35–37 | `self, errors` |  |
| [personal_information](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:39) | 39–57 | `data, account_email` |  |
| [academic_information](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:59) | 59–97 | `data, directory` |  |
| [financial_information](C:/Users/Ken/Desktop/unisync/app/utils/validators.py:99) | 99–114 | `data` |  |

