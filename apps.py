import streamlit as st
import pandas as pd
from supabase import create_client, Client

# --- 1. الاتصال بـ Supabase مع دعم Fallback ---
@st.cache_resource
def init_supabase() -> Client:
    # يحاول القراءة من Secrets أولاً، وإن لم يجدها يستخدم القيم المباشرة
    url = st.secrets.get("SUPABASE_URL", "https://amgadiqrqtvsftujnfyw.supabase.co")
    key = st.secrets.get("SUPABASE_KEY", "sb_publishable_7k6ee2-jIKlFfzsYv45z_w_9jd6ubhB")
    return create_client(url, key)

try:
    supabase = init_supabase()
except Exception as e:
    st.error(f"خطأ في تهيئة الاتصال بـ Supabase: {e}")

# --- 2. إعدادات الصفحة والجلسة ---
st.set_page_config(page_title="نظام إثبات التدريبات السحابي", page_icon="🎓", layout="wide")

if "user" not in st.session_state:
    st.session_state.user = None

# --- 3. شاشة تسجيل الدخول ---
def login_screen():
    st.title("🎓 نظام تسجيل وإثبات التدريبات")
    st.subheader("تسجيل الدخول")
    
    col1, _ = st.columns([1, 2])
    with col1:
        emp_id = st.text_input("الكود الوظيفي / اسم المستخدم")
        password = st.text_input("كلمة السر", type="password")
        
        if st.button("تسجيل الدخول", use_container_width=True):
            if not emp_id or not password:
                st.warning("يرجى إدخال الكود الوظيفي وكلمة السر.")
                return
                
            try:
                # الاستعلام عن المستخدم
                res = supabase.table('users').select('*').eq('employee_id', emp_id).eq('password', password).eq('status', 'active').execute()
                
                if res.data and len(res.data) > 0:
                    st.session_state.user = res.data[0]
                    st.success("تم تسجيل الدخول بنجاح!")
                    st.rerun()
                else:
                    st.error("❌ الكود الوظيفي أو كلمة السر غير صحيحة، أو الحساب غير نشط.")
            except Exception as e:
                st.error(f"⚠️ حدث خطأ أثناء الاتصال بقاعدة البيانات: {e}")

# --- 4. تغيير كلمة السر ---
def change_password_dialog():
    with st.expander("🔑 تغيير كلمة السر الخاصة بي"):
        old_pass = st.text_input("كلمة السر الحالية", type="password")
        new_pass = st.text_input("كلمة السر الجديدة", type="password")
        confirm_pass = st.text_input("تأكيد كلمة السر الجديدة", type="password")
        
        if st.button("تحديث كلمة السر"):
            if old_pass != st.session_state.user['password']:
                st.error("كلمة السر الحالية غير صحيحة.")
            elif new_pass != confirm_pass:
                st.error("كلمتا السر غير متطابقتين.")
            elif len(new_pass) < 4:
                st.warning("يرجى اختيار كلمة سر أقوى.")
            else:
                try:
                    supabase.table('users').update({'password': new_pass}).eq('id', st.session_state.user['id']).execute()
                    st.session_state.user['password'] = new_pass
                    st.success("تم تغيير كلمة السر بنجاح!")
                except Exception as e:
                    st.error(f"فشل تحديث كلمة السر: {e}")

# --- 5. لوحة الموظف ---
def employee_dashboard():
    user = st.session_state.user
    st.title(f"مرحباً بك، {user['full_name']} 👋")
    
    tab1, tab2 = st.tabs(["📝 تسجيل حضور تدريب", "📜 سجل تدريباتي"])
    
    with tab1:
        st.subheader("التدريبات المتاحة للتسجيل")
        
        try:
            # جلب التسجيلات السابقة للموظف
            records = supabase.table('training_records').select('training_id').eq('user_id', user['id']).execute()
            signed_training_ids = [r['training_id'] for r in records.data]
            
            # جلب التدريبات النشطة
            trainings_res = supabase.table('trainings').select('*').eq('status', 'active').execute()
            
            active_trainings = [t for t in trainings_res.data if t['id'] not in signed_training_ids]
            
            if not active_trainings:
                st.info("لا توجد تدريبات متاحة لتسجيل الحضور بها حالياً.")
            else:
                for t in active_trainings:
                    with st.expander(f"📌 {t['title']}"):
                        st.write(f"**الوصف:** {t['description'] or 'لا يوجد وصف'}")
                        st.write(f"**تاريخ الإضافة:** {t['created_at']}")
                        if st.button(f"أُقر بأني أتممت هذا التدريب ✅", key=f"btn_{t['id']}"):
                            try:
                                supabase.table('training_records').insert({
                                    'training_id': t['id'],
                                    'user_id': user['id']
                                }).execute()
                                st.success("تم تسجيل حضورك بنجاح!")
                                st.rerun()
                            except Exception as ex:
                                st.error(f"حدث خطأ أثناء التسجيل: {ex}")
        except Exception as e:
            st.error(f"خطأ في جلب البيانات: {e}")
    
    with tab2:
        st.subheader("التدريبات التي أتممتها")
        try:
            my_records = supabase.table('training_records').select('signed_at, trainings(title, description)').eq('user_id', user['id']).execute()
            
            if my_records.data:
                formatted_data = []
                for r in my_records.data:
                    formatted_data.append({
                        "اسم التدريب": r['trainings']['title'] if r.get('trainings') else "-",
                        "الوصف": r['trainings']['description'] if r.get('trainings') else "-",
                        "تاريخ ووقت الإقرار": r['signed_at']
                    })
                df = pd.DataFrame(formatted_data)
                st.dataframe(df, use_container_width=True)
            else:
                st.write("لم تقم بتسجيل أي تدريبات حتى الآن.")
        except Exception as e:
            st.error(f"خطأ في تحميل سجل التدريبات: {e}")

# --- 6. لوحة الأدمن والـ Master Admin ---
def admin_dashboard():
    role = st.session_state.user['role']
    st.title("🛡️ لوحة الإدارة والنظام")
    
    tab1, tab2, tab3 = st.tabs(["🎯 إدارة التدريبات", "🔍 المتابعة والتقارير", "👥 إدارة المستخدمين"])
    
    # --- تبويب التدريبات ---
    with tab1:
        st.subheader("إضافة تدريب جديد")
        title = st.text_input("اسم التدريب")
        description = st.text_area("وصف التدريب / المحتوى")
        if st.button("حفظ ونشر التدريب", type="primary"):
            if title:
                try:
                    supabase.table('trainings').insert({'title': title, 'description': description}).execute()
                    st.success(f"تم إضافة تدريب '{title}' بنجاح!")
                    st.rerun()
                except Exception as e:
                    st.error(f"فشل إضافة التدريب: {e}")
            else:
                st.warning("يرجى كتابة اسم التدريب.")
                
        st.divider()
        st.subheader("قائمة التدريبات الحالية")
        try:
            all_trainings = supabase.table('trainings').select('*').execute().data
            if all_trainings:
                for t in all_trainings:
                    status_icon = "🟢" if t['status'] == 'active' else "📦 (مؤرشف)"
                    with st.expander(f"{status_icon} {t['title']}"):
                        new_title = st.text_input("اسم التدريب", value=t['title'], key=f"title_{t['id']}")
                        new_desc = st.text_area("الوصف", value=t['description'] or "", key=f"desc_{t['id']}")
                        
                        c1, c2, c3 = st.columns(3)
                        if c1.button("حفظ التعديلات", key=f"edit_{t['id']}"):
                            supabase.table('trainings').update({'title': new_title, 'description': new_desc}).eq('id', t['id']).execute()
                            st.success("تم الحفظ!")
                            st.rerun()
                            
                        new_status = 'archived' if t['status'] == 'active' else 'active'
                        btn_label = "أرشفة التدريب" if t['status'] == 'active' else "إعادة تنشيط"
                        if c2.button(btn_label, key=f"status_{t['id']}"):
                            supabase.table('trainings').update({'status': new_status}).eq('id', t['id']).execute()
                            st.rerun()
                            
                        if c3.button("حذف نهائي ❌", key=f"del_{t['id']}"):
                            supabase.table('trainings').delete().eq('id', t['id']).execute()
                            st.success("تم الحذف!")
                            st.rerun()
        except Exception as e:
            st.error(f"خطأ في استعراض التدريبات: {e}")

    # --- تبويب التقارير ---
    with tab2:
        st.subheader("متابعة تسجيلات الحضور")
        search_type = st.radio("عرض حسب:", ["التدريب", "الموظف"], horizontal=True)
        
        try:
            if search_type == "التدريب":
                trainings = supabase.table('trainings').select('id, title').execute().data
                t_options = {t['title']: t['id'] for t in trainings}
                selected_t = st.selectbox("اختر التدريب:", list(t_options.keys()) if t_options else [])
                
                if selected_t:
                    t_id = t_options[selected_t]
                    records = supabase.table('training_records').select('id, signed_at, users(employee_id, full_name)').eq('training_id', t_id).execute().data
                    
                    if records:
                        formatted = [{
                            "ID التسجيل": r['id'],
                            "كود الموظف": r['users']['employee_id'] if r.get('users') else "-",
                            "اسم الموظف": r['users']['full_name'] if r.get('users') else "-",
                            "تاريخ الإقرار": r['signed_at']
                        } for r in records]
                        
                        df = pd.DataFrame(formatted)
                        st.dataframe(df.drop(columns=["ID التسجيل"]), use_container_width=True)
                        
                        st.write("---")
                        st.write("❌ **إلغاء تسجيل موظف:**")
                        rec_to_del = st.selectbox("اختر الموظف لإلغاء تسجيله:", 
                                                  options=records, 
                                                  format_func=lambda x: f"{x['users']['full_name'] if x.get('users') else 'مجهول'} ({x['users']['employee_id'] if x.get('users') else '-'})")
                        if st.button("حذف التسجيل"):
                            supabase.table('training_records').delete().eq('id', rec_to_del['id']).execute()
                            st.success("تم إلغاء التسجيل!")
                            st.rerun()
                    else:
                        st.info("لا توجد تسجيلات لهذا التدريب بعد.")
            else:
                users = supabase.table('users').select('id, full_name, employee_id').eq('role', 'employee').execute().data
                u_options = {f"{u['full_name']} ({u['employee_id']})": u['id'] for u in users}
                selected_u = st.selectbox("اختر الموظف:", list(u_options.keys()) if u_options else [])
                
                if selected_u:
                    u_id = u_options[selected_u]
                    records = supabase.table('training_records').select('signed_at, trainings(title, description)').eq('user_id', u_id).execute().data
                    if records:
                        formatted = [{
                            "اسم التدريب": r['trainings']['title'] if r.get('trainings') else "-",
                            "الوصف": r['trainings']['description'] if r.get('trainings') else "-",
                            "تاريخ الإقرار": r['signed_at']
                        } for r in records]
                        st.dataframe(pd.DataFrame(formatted), use_container_width=True)
                    else:
                        st.info("لم يسجل هذا الموظف في أي تدريب بعد.")
        except Exception as e:
            st.error(f"خطأ أثناء جلب التقارير: {e}")

    # --- تبويب المستخدمين ---
    with tab3:
        st.subheader("➕ إضافة حساب جديد")
        emp_code = st.text_input("الكود الوظيفي")
        emp_name = st.text_input("الاسم الكامل")
        emp_pass = st.text_input("كلمة السر المبدئية", value="123456")
        
        if role == 'master_admin':
            role_type = st.selectbox("نوع الحساب", ["employee", "admin"], format_func=lambda x: "موظف" if x == 'employee' else "مدير (Admin)")
        else:
            role_type = "employee"
            
        if st.button("إضافة الحساب", type="primary"):
            if emp_code and emp_name:
                try:
                    supabase.table('users').insert({
                        'employee_id': emp_code,
                        'full_name': emp_name,
                        'password': emp_pass,
                        'role': role_type
                    }).execute()
                    st.success(f"تم إضافة {emp_name} بنجاح!")
                    st.rerun()
                except Exception as e:
                    st.error(f"الكود الوظيفي هذا مضاف بالفعل أو حدث خطأ: {e}")
            else:
                st.warning("يرجى إكمال الحقول.")

        st.divider()
        st.subheader("👥 قائمة الحسابات")
        try:
            if role == 'master_admin':
                all_users = supabase.table('users').select('*').neq('role', 'master_admin').execute().data
            else:
                all_users = supabase.table('users').select('*').eq('role', 'employee').execute().data
                
            for u in all_users:
                u_status = "🟢" if u['status'] == 'active' else "📦 (مؤرشف)"
                role_name = "مدير" if u['role'] == 'admin' else "موظف"
                
                with st.expander(f"{u_status} {u['full_name']} ({u['employee_id']}) - [{role_name}]"):
                    new_u_pass = st.text_input("تغيير كلمة السر", value=u['password'], key=f"pass_{u['id']}")
                    
                    c1, c2, c3 = st.columns(3)
                    if c1.button("تحديث كلمة السر", key=f"btn_pass_{u['id']}"):
                        supabase.table('users').update({'password': new_u_pass}).eq('id', u['id']).execute()
                        st.success("تم التحديث!")
                    
                    target_status = 'archived' if u['status'] == 'active' else 'active'
                    btn_status_txt = "أرشفة الحساب" if u['status'] == 'active' else "تنشيط الحساب"
                    if c2.button(btn_status_txt, key=f"btn_stat_{u['id']}"):
                        supabase.table('users').update({'status': target_status}).eq('id', u['id']).execute()
                        st.rerun()
                        
                    if role == 'master_admin':
                        if c3.button("حذف الحساب ❌", key=f"btn_del_u_{u['id']}"):
                            supabase.table('users').delete().eq('id', u['id']).execute()
                            st.success("تم الحذف!")
                            st.rerun()
        except Exception as e:
            st.error(f"خطأ في عرض المستخدمين: {e}")

# --- 7. التوجيه ---
if st.session_state.user is None:
    login_screen()
else:
    st.sidebar.write(f"👤 **المستخدم:** {st.session_state.user['full_name']}")
    role_display = {'master_admin': '👑 Master Admin', 'admin': '🛡️ Admin', 'employee': '👷 موظف'}
    st.sidebar.write(f"🔑 **الصلاحية:** {role_display.get(st.session_state.user['role'])}")
    
    change_password_dialog()
    
    if st.sidebar.button("تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()
        
    if st.session_state.user['role'] in ['master_admin', 'admin']:
        admin_dashboard()
    else:
        employee_dashboard()
