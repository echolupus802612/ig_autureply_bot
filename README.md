IG Auto Reply Bot

這個專案是給 Instagram 留言關鍵字自動回應用的 Render/Flask 最小骨架。

功能
- 驗證 Meta Webhook
- 接收 Instagram 留言事件
- 關鍵字命中後先送 private reply
- 再公開回覆留言
- 用本地 JSON 檔避免同一 comment_id 重複處理

注意
- 這裡用的是 comment private reply + public comment reply 流程。
- Meta 實際支援能力會受你的帳號類型、App 權限、API 版本限制。
- 如果你的需求是完整 IG DM 對話，不是 comment private reply，還要再補 messaging 權限與不同 API 路徑。

Render 部署
1. 把整個 ig-auto-reply-bot 資料夾推到 GitHub。
2. Render 建立 New Web Service。
3. 連接 GitHub repo。
4. Render 會讀 render.yaml。
5. 在 Render 裡設定環境變數：
   - META_VERIFY_TOKEN
   - META_APP_SECRET
   - META_ACCESS_TOKEN
   - META_COMMENT_PUBLIC_REPLY
   - META_DM_MESSAGE
   - META_TRIGGER_KEYWORDS
6. 部署成功後，你會拿到一個公開網址，例如：
   https://your-service.onrender.com
7. Meta Webhooks 設定：
   - Callback URL: https://your-service.onrender.com/webhooks/meta/instagram
   - Verify Token: 你設定的 META_VERIFY_TOKEN

本機啟動
1. Python 3.11+。
2. 建立虛擬環境並安裝 requirements.txt。
3. 複製 .env.example 成 .env，填入真實值。
4. 啟動：python app.py

測試
- GET /health
- GET /webhooks/meta/instagram?hub.mode=subscribe&hub.verify_token=你的token&hub.challenge=123

檔案
- app.py: Flask 入口與 Webhook 路由
- services/meta_api.py: Meta API 呼叫封裝
- services/store.py: comment 去重儲存
- render.yaml: Render 部署設定
