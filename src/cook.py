import streamlit as st
import PIL.Image
import datetime
import os
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

st.title("ストレスフリーCOOKING🍳")

import urllib.parse

# 1. HTMLコード
html_code = """
<script src="https://cdnjs.cloudflare.com/ajax/libs/nosleep/0.12.0/NoSleep.min.js"></script>
<div style="background-color: #f0f2f6; padding: 15px; border-radius: 10px; text-align: center; font-family: sans-serif;">
    <div id="status" style="margin-bottom: 10px; font-weight: bold; color: #333;">📱 画面消灯：通常</div>
    <button id="toggle" style="width: 100%; padding: 12px; background-color: #ff4b4b; color: white; border: none; border-radius: 8px; font-size: 16px; cursor: pointer; font-weight: bold;">
        画面をずっと点けておく（ON / OFF）
    </button>
</div>
<script>
    var noSleep = new NoSleep();
    var wakeLockEnabled = false;
    var toggleEl = document.getElementById('toggle');
    var statusEl = document.getElementById('status');

    toggleEl.addEventListener('click', function() {
        if (!wakeLockEnabled) {
            noSleep.enable();
            wakeLockEnabled = true;
            statusEl.innerText = "📱 画面消灯：防止中 🌟";
            statusEl.style.color = "#00c853";
            toggleEl.style.backgroundColor = "#00c853";
            toggleEl.innerText = "画面消灯防止を解除する";
        } else {
            noSleep.disable();
            wakeLockEnabled = false;
            statusEl.innerText = "📱 画面消灯：通常";
            statusEl.style.color = "#333";
            toggleEl.style.backgroundColor = "#ff4b4b";
            toggleEl.innerText = "画面をずっと点けておく";
        }
    }, false);
</script>
"""

# 2. 【重要】Base64ではなく「URLエンコード」を使い、さらに「utf-8」だと明記しまス
encoded_html = urllib.parse.quote(html_code)
data_url = f"data:text/html;charset=utf-8,{encoded_html}"

# 3. st.iframe でこの URL を読み込みまス
st.iframe(src=data_url, height=160)

# 環境変数からAPIキーを取り出す
api_key = os.getenv("GEMINI_API_KEY")

# 鍵が見つからない時のためのチェック！
if not api_key:
    st.error("APIキーが見つかりませン。 .envファイルに GEMINI_API_KEY が正しく書かれているか確認してくださイ。")
    st.stop() # ここで処理を止めてあげまス

# --- セッション状態の初期化 ---
if 'recipe_steps' not in st.session_state:
    st.session_state.recipe_steps = []
    st.session_state.current_step = 0
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = [] # チャット履歴用デス

if api_key:
    client = genai.Client(api_key=api_key)

    def reset_app():
        st.session_state.recipe_steps = []
        st.session_state.current_step = 0
        st.session_state.saved_ingredients = ""

    common_conditions = """
    1. 【絶対厳守】生肉・生魚は、菜箸やトングを使って『パックから直接』フライパンや耐熱容器に移動させて。
    2. 調理中に「袋」や「パック」を加熱器具に近づけるのは、溶けるので厳禁デス。
    3. 生肉には手で一切触らない（手袋も不可）。菜箸などを魔法の杖だと思って使って！
    4. 使う鍋・フライパンは0か1つ、耐熱容器も0か1つまで。
    5. 生肉・生魚は切らずに加熱し、切る必要がある場合は「火が通った後」にキッチンバサミ等で対応して。（野菜は加熱前に切ってOK）
    6. ボウル・ザルは使わない。
    7. 塩・砂糖・黒胡椒・醤油・サラダ油・オリーブオイル・ごま油・みりん・酒・酢・小麦粉・片栗粉・顆粒だし・コンソメスープの素・鶏ガラスープの素・ケチャップ・マヨネーズ・豆板醤・だし入り味噌は常にあるものとする（必ずしも使用する必要はない）。
    8. 各工程の文章内で、必ず『使う調味料の量（例：醤油大さじ1）』を毎回記載して。
    9. 出力は [STEP1] 工程... [STEP2] 工程... の形式で。
    10. 料理初心者でもわかるように、工程はできるだけシンプルに、かつ具体的に書いて（ユーモアを交えつつ、タメ口使用）。
    11. 一番最初に、今回の料理の概要と全行程の時間と、今回実際に使う食材・調味料・調理器具だけを必ず明記して。
    12. 概要や工程には、ユーザーが入力した食材と、前述の「常にある調味料」以外のものは一切登場させない。例外・特別は一切認めない。
    13. 工程の最初に、時間・食材・調味料・調理器具を必ず明記して。
    14. 【事実のみ】目の前にある食材だけで完結させて。架空の調味料（にんにくチューブ等）を召喚したら、その時点でシェフ失格だよ。
    """

    # --- 入力セクション ---
    # option = st.radio("入力方法", ("テキスト入力", "カメラで撮影"), on_change=reset_app)
    option = ""

    input_data = None
    if option == "カメラで撮影":
        img_file = st.camera_input("食材を撮ってください")
        if img_file:
            # 画像があるときだけボタンを表示
            if st.button("この画像でレシピ生成", use_container_width=True):
                # 画像の読み込みと前処理
                try:
                    input_data = PIL.Image.open(img_file)
                except Exception as e:
                    st.error(f"画像の読み込みに失敗しました: {e}")
    else:
        # --- テキスト/音声入力セクション ---
        if "text_input_val" not in st.session_state:
            st.session_state.text_input_val = ""

        audio_data = st.audio_input("声で食材を入力")

        if audio_data:
            current_audio_bytes = audio_data.getvalue()
            if "last_audio" not in st.session_state or st.session_state.last_audio != current_audio_bytes:
                with st.spinner("声を文字に変換中デス..."):
                    try:
                        audio_part = types.Part.from_bytes(
                            data=current_audio_bytes,
                            mime_type="audio/wav"
                        )
                        res = client.models.generate_content(
                            model="gemini-3.1-flash-lite-preview",
                            contents=[
                                "この音声から、食材の名前とその分量（あれば）をすべて抜き出して、日本語のカンマ区切りで教えて。余計な挨拶や説明は一切不要デス。例：鶏肉400g, 玉ねぎ1個",
                                audio_part
                            ]
                        )
                        
                        # 【ここが重要！】
                        # 1. 共通の変数に保存
                        result_text = res.text.strip()
                        st.session_state.text_input_val = result_text
                        # 2. テキストエリアの内部メモリ(key="main_text_area")を直接書き換え！
                        st.session_state["main_text_area"] = result_text
                        
                        st.session_state.last_audio = current_audio_bytes
                        # rerun() は、状態変更後にUIを更新するために必要
                        st.rerun() 
                    except Exception as e:
                        st.error(f"文字起こしに失敗しましタ...: {e}")

        # テキストエリア
        # value ではなく st.session_state["main_text_area"] を直接使う形になりまス
        text_input = st.text_input(
            "食材を入力（手入力もOK）", 
            key="main_text_area" # これがメモリの名前デス
        )

        # --- スライダー（見た目はそのまま、中身を分かりやすくしまス） ---
        recipe_temp_setting = st.slider(
            "レシピの独創性", 
            min_value=0.0, 
            max_value=2.0, 
            value=1.0, 
            step=1.0, # 0.0, 1.0, 2.0 の3段階にしまス
            help="0=鉄壁の定番、1=普通（デフォルト）、2=独創性爆発"
        )
        
        if st.button("レシピ生成", use_container_width=True):
            if text_input.strip():
                input_data = text_input
                st.session_state.saved_ingredients = text_input # 保存用

                # 1. 設定値に応じて「指示」と「温度」をセットで決める
                if recipe_temp_setting == 0.0:
                    # 【鉄壁モード】
                    target_temp = 0.2
                    instruction = "\n\n【指令：鉄壁の定番】上記にある常備調味料の範囲内で、絶対に失敗しない、誰にでも愛されるド定番の味付けにして。冒険は一切禁止デス。"
                elif recipe_temp_setting == 1.0:
                    # 【いつものモード】
                    target_temp = 1.0
                    instruction = "\n\n【指令：ほどよい独創性】上記にある常備調味料の範囲内で、独創性を意識しながら美味しくて作りやすいレシピにして。"
                else:
                    # 【独創性爆発モード】
                    target_temp = 2.0
                    instruction = "\n\n【指令：独創性MAX】定番は禁止！上記にある常備調味料の範囲内で『意外な組み合わせ』で冒険心のあるレシピにして。"

    # 実際にGeminiにリクエストを送る心臓部デス
    if input_data and not st.session_state.recipe_steps:
        with st.spinner("レシピを考えてス..."):
            try:
                prompt = f"食材:{input_data}\n条件:{common_conditions}" + instruction

                response = client.models.generate_content(
                    model="gemini-3.1-flash-lite-preview", 
                    contents=[prompt],
                    config=types.GenerateContentConfig(temperature=target_temp,top_p=0.95) # Top-Pは言葉の選択肢を広げておく設定
                )

                # [STEP] で分割してリスト化
                # response.text が空でないことを確認
                if response.text:
                    steps = [s.strip() for s in response.text.split('[STEP') if s.strip()]
                    st.session_state.recipe_steps = steps
                    st.rerun() # 生成されたら一度画面をリフレッシュしてナビを表示しまス
                else:
                    st.error("レシピ生成に失敗しました。応答が空です。")
            except Exception as e:
                st.error(f"レシピ生成中にエラーが発生しました: {e}")


    # --- ナビゲーションセクション ---
    if st.session_state.recipe_steps:
        st.divider()
        
        curr = st.session_state.current_step
        total = len(st.session_state.recipe_steps)

        # 改行を画面に反映させるための魔法の1行
        display_text = st.session_state.recipe_steps[curr].replace("\n", "  \n")
        st.subheader(f"工程 {curr + 1} / {total}")
        st.info(display_text)

        st.write("") # スペース
        
        # 1行目：【次へ】
        if curr < total - 1:
            if st.button("▶︎ 次へ進む", use_container_width=True, type="primary"):
                st.session_state.current_step += 1
                st.rerun()
        
        # 2行目：【前へ】を左、【最初から】を右に並べる
        col_prev, col_start = st.columns(2) # 変数の順番を入れ替えましタ
        with col_prev:
            if curr > 0:
                if st.button("◀︎ 前へ", use_container_width=True):
                    st.session_state.current_step -= 1
                    st.rerun()
        with col_start:
            if curr > 0:
                if st.button("⏮ 最初から", use_container_width=True):
                    st.session_state.current_step = 0 # 工程1に戻りまス
                    st.rerun()

        # --- 💬 レシピへの質問チャットセクション ---
        st.write("---")
        st.subheader("💬 このレシピについて質問しまスか？")
        
        # 1. 履歴を表示
        for chat in st.session_state.chat_history:
            with st.chat_message(chat["role"]):
                st.write(chat["content"])

        # 2. 入力ボックスをフォームで作成（columnsを外して横幅いっぱいに！）
        with st.form(key="chat_form", clear_on_submit=True):
            # これで横幅いっぱいに広がりまス！
            user_query = st.text_input("質問を入力してくださイ（例：代用できる？）", key="chat_input_text")
            
            # 送信ボタンも横いっぱいに広げると押しやすいデス
            submit_button = st.form_submit_button("質問を送信する", use_container_width=True)

        if submit_button and user_query:
            st.session_state.chat_history.append({"role": "user", "content": user_query})
            
            # お返事の生成処理
            with st.chat_message("assistant"):
                with st.spinner("確認中デス..."):
                    full_recipe_context = "\n".join(st.session_state.recipe_steps)
                    past_conversation = ""
                    for chat in st.session_state.chat_history[:-1]:
                        role = "ユーザー" if chat["role"] == "user" else "あなた"
                        past_conversation += f"{role}: {chat['content']}\n"

                    q_prompt = (
                        f"あなたは料理研究家です。以下のレシピと、これまでの会話の流れを完全に踏まえて回答してください。\n\n"
                        f"【レシピ】\n{full_recipe_context}\n\n"
                        f"【これまでの会話】\n{past_conversation}\n\n"
                        f"【最新の質問】\n{user_query}"
                    )
                    res = client.models.generate_content(model="gemini-3.1-flash-lite-preview", contents=q_prompt)
                    answer = res.text
                    st.session_state.chat_history.append({"role": "assistant", "content": answer})
            st.rerun()

        # 3. 最後に「保存」や「リセット」のボタンを配置
        now_str = datetime.datetime.now().strftime("%Y%m%d%H%M")
        full_content = f"■生成日時：{now_str}\n"

        # 独創性設定を日本語のラベルに変換しまス
        temp_label = "1.0 普通"
        if recipe_temp_setting == 0.0: temp_label = "0.0 鉄壁（定番）"
        elif recipe_temp_setting == 2.0: temp_label = "2.0 独創性爆発"
        full_content += f"■独創性設定：{temp_label}\n"

        ingredients = st.session_state.get('saved_ingredients', '不明')
        full_content += f"■入力食材：{ingredients}\n\n"
        
        for i, s in enumerate(st.session_state.recipe_steps):
            full_content += f"STEP {i+1}:\n{s}\n\n"
        if st.session_state.chat_history:
            full_content += "\n------------------ 質問記録 ------------------\n"
            for c in st.session_state.chat_history:
                name = "見習い" if c["role"] == "user" else "Gemini"
                full_content += f"\n★★{name}: {c['content']}\n"
        
        # 保存ボタン
        st.download_button(
            label="📥 全てまとめて保存する",
            data=b'\xef\xbb\xbf' + full_content.encode('utf-8'),
            file_name=f"recipe_{now_str}.txt",
            mime="text/plain",
            use_container_width=True
        )

        # リセットボタン
        if st.button("✅ 全て完了！リセット", use_container_width=True):
            reset_app()
            st.rerun()
