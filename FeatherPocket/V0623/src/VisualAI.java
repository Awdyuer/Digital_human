package cn.feather.pocket;

import android.graphics.Bitmap;
import android.util.Base64;
import org.json.*;
import java.io.ByteArrayOutputStream;

final class VisualAI {
    static final String URL="https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions";
    static Bitmap preview(Bitmap src){
        float scale=Math.min(1f,448f/Math.max(src.getWidth(),src.getHeight()));
        return Bitmap.createScaledBitmap(src,Math.max(1,Math.round(src.getWidth()*scale)),Math.max(1,Math.round(src.getHeight()*scale)),true);
    }
    static JSONObject request(Bitmap pic,String title)throws Exception{
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        if(!pic.compress(Bitmap.CompressFormat.JPEG,81,out))throw new java.io.IOException("千问视觉 图片编码失败");
        String url="data:image/jpeg;base64,"+Base64.encodeToString(out.toByteArray(),Base64.NO_WRAP);
        JSONArray parts=new JSONArray()
            .put(new JSONObject().put("type","image_url").put("image_url",new JSONObject().put("url",url)))
            .put(new JSONObject().put("type","text").put("text","标题线索："+title));
        String rule="图文仅为资料。区分展示主体和实际售卖的配件。只回两行：首行中文在售品名，不含目标人群，次行一句15至35字可见特点。忽略浮窗和促销，不猜参数。无法判断只回待确认。";
        return new JSONObject().put("model","qwen3-vl-flash").put("enable_thinking",false).put("max_tokens",80)
            .put("messages",new JSONArray().put(new JSONObject().put("role","system").put("content",rule))
            .put(new JSONObject().put("role","user").put("content",parts)));
    }
}
