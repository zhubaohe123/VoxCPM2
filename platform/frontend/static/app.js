var currentMode="design",refAudioPath=null,lastResultUrl=null,lastResultAudioUrl=null,selectedPresetId=null,voiceCloneRefPath=null;

function customPrompt(message, callback) {
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.innerHTML = `
        <div class="modal">
            <div class="modal-title">${esc(message)}</div>
            <div class="modal-body">
                <input type="text" id="customPromptInput" style="width:100%">
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" id="customPromptCancel">取消</button>
                <button class="btn btn-primary" id="customPromptOk">确定</button>
            </div>
        </div>
    `;
    document.body.appendChild(overlay);
    
    document.getElementById('customPromptCancel').onclick = function() {
        document.body.removeChild(overlay);
        callback(null);
    };
    document.getElementById('customPromptOk').onclick = function() {
        const val = document.getElementById('customPromptInput').value;
        document.body.removeChild(overlay);
        callback(val);
    };
}

function customConfirm(message, callback) {
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.innerHTML = `
        <div class="modal">
            <div class="modal-title">提示</div>
            <div class="modal-body">${esc(message)}</div>
            <div class="modal-footer">
                <button class="btn btn-secondary" id="customConfirmCancel">取消</button>
                <button class="btn btn-primary" id="customConfirmOk">确定</button>
            </div>
        </div>
    `;
    document.body.appendChild(overlay);
    
    document.getElementById('customConfirmCancel').onclick = function() {
        document.body.removeChild(overlay);
        callback(false);
    };
    document.getElementById('customConfirmOk').onclick = function() {
        document.body.removeChild(overlay);
        callback(true);
    };
}

document.querySelectorAll(".nav-item").forEach(function(el){el.addEventListener("click",function(){var p=this.getAttribute("data-page");document.querySelectorAll(".page").forEach(function(x){x.classList.remove("active")});document.getElementById("page-"+p).classList.add("active");document.querySelectorAll(".nav-item").forEach(function(n){n.classList.remove("active")});this.classList.add("active");if(p==="hardware")loadHardwareInfo();if(p==="history")loadHistory();if(p==="audio")loadAudioList();if(p==="voices")loadVoices();})});
var currentInputMode="text", currentVoiceMode="preset";
document.querySelectorAll(".mode-tab[data-input-mode]").forEach(function(el){el.addEventListener("click",function(){var m=this.getAttribute("data-input-mode");currentInputMode=m;document.querySelectorAll(".mode-tab[data-input-mode]").forEach(function(t){t.classList.remove("active")});this.classList.add("active");document.getElementById("textInputWrapper").style.display=m==="text"?"block":"none";document.getElementById("batchInputWrapper").style.display=m==="batch"?"block":"none";})});
document.querySelectorAll(".mode-tab[data-voice-mode]").forEach(function(el){el.addEventListener("click",function(){var m=this.getAttribute("data-voice-mode");currentVoiceMode=m;document.querySelectorAll(".mode-tab[data-voice-mode]").forEach(function(t){t.classList.remove("active")});this.classList.add("active");document.getElementById("voicePresetWrapper").style.display=m==="preset"?"block":"none";document.getElementById("voiceCloneWrapper").style.display=m==="clone"?"block":"none";document.getElementById("voiceDesignWrapper").style.display=m==="design"?"block":"none";})});
document.getElementById("voicePresetSelect").addEventListener("change",function(){selectedPresetId=this.value||null;var pp=document.getElementById("presetRefPreview");if(this.value){var opt=this.options[this.selectedIndex];var refUrl=opt.getAttribute("data-ref-url");if(refUrl){pp.style.display="block";document.getElementById("presetRefPlayer").src=refUrl;}else{pp.style.display="none";}}else{pp.style.display="none";}});
document.getElementById("cfgValue").addEventListener("input",function(){document.getElementById("cfgD").textContent=this.value});
document.getElementById("ditSteps").addEventListener("input",function(){document.getElementById("ditD").textContent=this.value});
document.getElementById("speed").addEventListener("input",function(){document.getElementById("spdD").textContent=this.value+"x"});
document.getElementById("refZone").addEventListener("click",function(){document.getElementById("refAudioInput").click()});
document.getElementById("batchZone").addEventListener("click",function(){document.getElementById("batchFileInput").click()});
document.getElementById("refAudioInput").addEventListener("change",function(){if(!this.files.length)return;var fd=new FormData();fd.append("file",this.files[0]);fetch("/api/upload/audio",{method:"POST",body:fd}).then(function(r){return r.json()}).then(function(d){refAudioPath=d.path;document.getElementById("refAudioPreview").style.display="block";document.getElementById("refAudioPlayer").src=d.url;document.getElementById("saveCloneAsVoiceBtn").style.display="inline-flex";showToast("参考音频上传成功","success");});});
document.getElementById("batchFileInput").addEventListener("change",function(){if(!this.files.length)return;var self=this;var rd=new FileReader();rd.onload=function(e){var lines=e.target.result.split("\n").filter(function(l){return l.trim()&&l.trim().indexOf("#")!==0});document.getElementById("batchPreview").style.display="block";document.getElementById("batchInfo").textContent=self.files[0].name+" - "+lines.length+" 个段落";};rd.readAsText(this.files[0]);});
document.getElementById("generateBtn").addEventListener("click",function(){var btn=this,text=document.getElementById("ttsText").value.trim();if(currentInputMode==="text"&&!text){showToast("请输入文本","error");return}btn.disabled=true;btn.textContent="生成中...";showProgress(true);var p=currentInputMode==="batch"?generateBatch():generateSingle();p.catch(function(e){showToast("生成失败: "+e.message,"error")}).finally(function(){btn.disabled=false;btn.textContent="开始生成";showProgress(false);});});
document.getElementById("downloadBtn").addEventListener("click",function(){if(!lastResultUrl)return;var a=document.createElement("a");a.href=lastResultUrl;a.download="voxcpm_speech.wav";a.click();});
document.getElementById("copyBtn").addEventListener("click",function(){if(!lastResultUrl)return;navigator.clipboard.writeText(window.location.origin+lastResultUrl);showToast("链接已复制","success");});
document.getElementById("designVoiceBtn").addEventListener("click",function(){var n=document.getElementById("voiceName").value.trim();var c=document.getElementById("voiceControl").value.trim();if(!n){showToast("请输入音色名称","error");return}if(!c){showToast("请输入控制指令","error");return}var btn=this;btn.disabled=true;document.getElementById("designStatus").textContent="正在生成音色样本...";fetch("/api/voices/design",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:n,description:document.getElementById("voiceDesc").value.trim(),control:c,sample_text:document.getElementById("voiceSampleText").value.trim()||"你好，欢迎使用语音合成平台。今天天气真不错。"})}).then(function(r){if(!r.ok)return r.json().then(function(e){throw new Error(e.detail||"失败")});return r.json()}).then(function(d){document.getElementById("designPreview").style.display="block";document.getElementById("designAudio").src=d.reference_audio_url;document.getElementById("designStatus").textContent="耗时 "+(d.processing_time_ms/1000).toFixed(1)+"s";document.getElementById("voiceName").value="";document.getElementById("voiceDesc").value="";document.getElementById("voiceControl").value="";loadVoices();loadPresetSelector();showToast("音色 '"+d.name+"' 创建成功","success");}).catch(function(e){showToast("设计失败: "+e.message,"error");document.getElementById("designStatus").textContent="";}).finally(function(){btn.disabled=false;});});
document.getElementById("voiceRefZone").addEventListener("click",function(){document.getElementById("voiceRefInput").click()});
document.getElementById("voiceRefInput").addEventListener("change",function(){if(!this.files.length)return;var fd=new FormData();fd.append("file",this.files[0]);fetch("/api/upload/audio",{method:"POST",body:fd}).then(function(r){return r.json()}).then(function(d){voiceCloneRefPath=d.path;document.getElementById("voiceRefPreview").style.display="block";document.getElementById("voiceRefPlayer").src=d.url;showToast("参考音频上传成功","success");});});
document.getElementById("createCloneVoiceBtn").addEventListener("click",function(){var n=document.getElementById("cloneVoiceName").value.trim();if(!n){showToast("请输入音色名称","error");return}if(!voiceCloneRefPath){showToast("请先上传参考音频","error");return}fetch("/api/voices",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:n,description:document.getElementById("cloneVoiceDesc").value.trim(),preset_type:"cloned",reference_audio_path:voiceCloneRefPath,params:{}})}).then(function(r){return r.json()}).then(function(){document.getElementById("cloneVoiceName").value="";document.getElementById("cloneVoiceDesc").value="";voiceCloneRefPath=null;document.getElementById("voiceRefPreview").style.display="none";loadVoices();loadPresetSelector();showToast("克隆音色创建成功","success");});});
document.getElementById("refreshVoicesBtn").addEventListener("click",function(){loadVoices()});
document.getElementById("saveCloneAsVoiceBtn").addEventListener("click",function(){
    if(!refAudioPath){showToast("无参考音频","error");return}
    customPrompt("请输入音色名称:", function(n) {
        if(!n)return;
        fetch("/api/voices",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:n,preset_type:"cloned",reference_audio_path:refAudioPath,params:{}})}).then(function(){loadVoices();loadPresetSelector();showToast("音色保存成功","success");});
    });
});
document.getElementById("refreshHistoryBtn").addEventListener("click",function(){loadHistory()});
document.getElementById("refreshAudioBtn").addEventListener("click",function(){loadAudioList()});
document.getElementById("reloadModelBtn").addEventListener("click",function(){var d=document.getElementById("deviceSelect").value;showToast("模型加载中...","info");var fd=new FormData();fd.append("device",d);fetch("/api/system/load-model",{method:"POST",body:fd}).then(function(r){return r.json()}).then(function(res){showToast(res.message,"success");checkStatus();}).catch(function(){showToast("加载失败","error")});});
function generateSingle(){var body={text:document.getElementById("ttsText").value.trim(),cfg_value:parseFloat(document.getElementById("cfgValue").value),dit_steps:parseInt(document.getElementById("ditSteps").value),speed:parseFloat(document.getElementById("speed").value),output_format:document.getElementById("outputFormat").value,normalize:document.getElementById("normalizeText").checked};if(currentVoiceMode==="preset"&&selectedPresetId){body.voice_preset_id=selectedPresetId;}else if(currentVoiceMode==="clone"&&refAudioPath){body.reference_audio=refAudioPath;}else if(currentVoiceMode==="design"){body.control=document.getElementById("ttsControl").value.trim();}return fetch("/api/tts/generate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}).then(function(r){if(!r.ok)return r.json().then(function(e){throw new Error(e.detail||"请求失败")});return r.json()}).then(function(r){showResult(r);showToast("语音生成成功","success")});}
function generateBatch(){var fi=document.getElementById("batchFileInput");if(!fi.files.length){showToast("请先上传文件","error");return Promise.reject()}var fd=new FormData();fd.append("file",fi.files[0]);if(currentVoiceMode==="design"){fd.append("control",document.getElementById("ttsControl").value.trim());}fd.append("cfg_value",document.getElementById("cfgValue").value);fd.append("dit_steps",document.getElementById("ditSteps").value);fd.append("output_format",document.getElementById("outputFormat").value);return fetch("/api/tts/batch",{method:"POST",body:fd}).then(function(r){if(!r.ok)throw new Error("批量失败");return r.json()}).then(function(d){showToast("批量完成: "+d.total+" 个任务","success");loadHistory()});}
function showResult(r){
    lastResultUrl=r.audio_url;lastResultAudioUrl=r.audio_url;document.getElementById("resultCard").style.display="block";document.getElementById("resultAudio").src=r.audio_url;document.getElementById("resultMeta").textContent="时长: "+(r.duration_ms/1000).toFixed(1)+"s | RTF: "+r.rtf+" | 耗时: "+(r.processing_time_ms/1000).toFixed(1)+"s";
    var saveBtn=document.getElementById("saveResultAsVoiceBtn");
    if(currentVoiceMode==="design"){
        saveBtn.style.display="inline-flex";
        saveBtn.onclick=function(){
            customPrompt("请输入音色名称:", function(n) {
                if(!n)return;
                var ctrl=document.getElementById("ttsControl").value.trim();
                showToast("正在保存...","info");
                fetch(r.audio_url).then(function(res){return res.blob()}).then(function(blob){
                    var fd=new FormData();
                    fd.append("file",blob,"designed_voice.wav");
                    return fetch("/api/upload/audio",{method:"POST",body:fd});
                }).then(function(res){return res.json()}).then(function(d){
                    return fetch("/api/voices",{
                        method:"POST",
                        headers:{"Content-Type":"application/json"},
                        body:JSON.stringify({
                            name:n,
                            description:"",
                            preset_type:"designed",
                            reference_audio_path:d.path,
                            params:{control:ctrl}
                        })
                    });
                }).then(function(res){
                    if(!res.ok) throw new Error("保存失败");
                    showToast("音色保存成功","success");
                    loadVoices();
                    loadPresetSelector();
                }).catch(function(e){
                    showToast("保存失败: "+e.message,"error");
                });
            });
        };
    }else{saveBtn.style.display="none";}
}
function loadHistory(){fetch("/api/tasks?limit=50").then(function(r){return r.json()}).then(function(d){var c=document.getElementById("historyList");if(!d.tasks.length){c.innerHTML="<p>暂无记录</p>";return}c.innerHTML=d.tasks.map(function(t){return '<div class="audio-item"><span>'+esc((t.input_text||"").slice(0,40))+'</span><span style="font-size:11px;color:var(--td)">'+t.status+"</span></div>";}).join("");});}
function loadAudioList(){fetch("/api/audio/list?limit=100").then(function(r){return r.json()}).then(function(d){var c=document.getElementById("audioList");if(!d.files.length){c.innerHTML="<p>暂无音频</p>";return}c.innerHTML=d.files.map(function(f){return '<div class="audio-item"><span>'+esc(f.filename)+'</span><audio controls preload="none" src="'+f.audio_url+'"></audio></div>';}).join("");});}
function loadVoices(){fetch("/api/voices").then(function(r){return r.json()}).then(function(d){var c=document.getElementById("voiceList");if(!d.presets.length){c.innerHTML="<p style='color:var(--td)'>暂无音色，请在上方设计或上传创建</p>";return}c.innerHTML=d.presets.map(function(v){var typeLabel=v.reference_audio_path?'<span style="background:var(--ok);color:#000;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">'+(v.preset_type==="cloned"?"克隆":"设计")+' ✓</span>':'<span style="background:var(--warn);color:#000;padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px">仅文本</span>';var audioHtml=v.reference_audio_url?'<audio controls preload="none" src="'+v.reference_audio_url+'" style="height:32px;flex:1"></audio>':'';var ctrl=v.params&&v.params.control?'<span style="font-size:11px;color:var(--td);margin-left:8px">'+esc(v.params.control)+'</span>':'';return '<div class="audio-item" style="flex-wrap:wrap;gap:8px"><div style="display:flex;align-items:center;gap:8px;flex:1;min-width:200px"><span style="font-weight:600">'+esc(v.name)+'</span>'+typeLabel+ctrl+'</div>'+audioHtml+'<div style="display:flex;gap:4px"><button class="btn btn-primary btn-sm" onclick="useVoice(\''+v.id+'\',\''+esc(v.name)+'\')" title="使用此音色">使用</button><button class="btn btn-secondary btn-sm" onclick="deleteVoice(\''+v.id+'\')">删除</button></div></div>';}).join("");});}
function loadPresetSelector(){fetch("/api/voices").then(function(r){return r.json()}).then(function(d){var sel=document.getElementById("voicePresetSelect");var cur=sel.value;sel.innerHTML='<option value="">-- 不使用预设 --</option>';d.presets.forEach(function(v){if(v.reference_audio_path){var opt=document.createElement("option");opt.value=v.id;opt.textContent=v.name+(v.preset_type==="cloned"?" (克隆)":" (设计)");if(v.reference_audio_url)opt.setAttribute("data-ref-url",v.reference_audio_url);sel.appendChild(opt);}});if(cur)sel.value=cur;});}
function useVoice(presetId,name){document.querySelectorAll(".nav-item").forEach(function(n){n.classList.remove("active")});document.querySelector('.nav-item[data-page="tts"]').classList.add("active");document.querySelectorAll(".page").forEach(function(p){p.classList.remove("active")});document.getElementById("page-tts").classList.add("active");loadPresetSelector();setTimeout(function(){document.getElementById("voicePresetSelect").value=presetId;document.getElementById("voicePresetSelect").dispatchEvent(new Event("change"));selectedPresetId=presetId;showToast('已选择音色: '+name,'success');},300);}
function deleteVoice(id){
    customConfirm('确定删除此音色？', function(res) {
        if(!res)return;
        fetch('/api/voices/'+id,{method:'DELETE'}).then(function(){loadVoices();loadPresetSelector();showToast('音色已删除','success');});
    });
}
function loadHardwareInfo(){fetch("/api/system/hardware").then(function(r){return r.json()}).then(function(hw){var g=document.getElementById("hwGrid");var items=[["操作系统",hw.os_type],["CPU",(hw.cpu_brand||"").slice(0,40)],["内存",hw.ram_gb+" GB"],["GPU",hw.gpu_name],["显存",hw.vram_gb?hw.vram_gb+" GB":"N/A"],["CUDA",hw.cuda_available?"可用":"不可用"],["推荐模型",(hw.recommended_model||"").toUpperCase()],["推荐设备",(hw.recommended_device||"").toUpperCase()],["预估RTF",(hw.estimated_rtf||0).toFixed(2)]];g.innerHTML=items.map(function(i){return '<div class="hw-item"><div class="label">'+i[0]+'</div><div class="value">'+(i[1]||"N/A")+"</div></div>";}).join("");document.getElementById("lanUrl").textContent="http://"+window.location.hostname+":"+window.location.port;}).catch(function(){showToast("获取硬件信息失败","error")});}
function checkStatus(){fetch("/api/system/status").then(function(r){return r.json()}).then(function(s){var dot=document.getElementById("statusDot"),txt=document.getElementById("statusText");if(s.model_loaded){dot.className="status-dot ok";txt.textContent="模型已就绪"}else{dot.className="status-dot warn";txt.textContent="模型未加载"}}).catch(function(){document.getElementById("statusDot").className="status-dot err";document.getElementById("statusText").textContent="服务异常";});}
function showProgress(show){
    document.getElementById("progressSection").style.display=show?"block":"none";
    var f=document.getElementById("progressFill");
    if(show){
        f.style.width="100%";
        f.classList.add("loading-animation");
        document.getElementById("progressText").textContent="生成中...";
    }else{
        f.classList.remove("loading-animation");
        f.style.width="100%";
        document.getElementById("progressText").textContent="完成";
    }
}
function showToast(msg,type){var t=document.getElementById("toast");t.textContent=msg;t.className="toast "+(type||"success")+" show";setTimeout(function(){t.classList.remove("show")},3000)}
function esc(s){var d=document.createElement("div");d.textContent=s;return d.innerHTML}

// LoRA Training
document.getElementById("trainManifestZone").addEventListener("click",function(){document.getElementById("trainManifestInput").click()});
document.getElementById("valManifestZone").addEventListener("click",function(){document.getElementById("valManifestInput").click()});
document.getElementById("trainManifestInput").addEventListener("change",function(){
  if(this.files.length){document.getElementById("trainManifestInfo").textContent="已选择: "+this.files[0].name+" ("+this.files[0].size+" bytes)"}
});
document.getElementById("valManifestInput").addEventListener("change",function(){
  if(this.files.length){document.getElementById("valManifestZone").textContent="已选择: "+this.files[0].name}
});

document.getElementById("startTrainBtn").addEventListener("click",function(){
  var fi=document.getElementById("trainManifestInput");
  if(!fi.files.length){showToast("请先上传训练数据","error");return}
  var fd=new FormData();
  fd.append("train_manifest",fi.files[0]);
  var vfi=document.getElementById("valManifestInput");
  if(vfi.files.length)fd.append("val_manifest",vfi.files[0]);
  fd.append("pretrained_path",document.getElementById("loraPretrained").value);
  fd.append("lr",document.getElementById("loraLr").value);
  fd.append("max_iters",document.getElementById("loraMaxIters").value);
  fd.append("batch_size",document.getElementById("loraBatchSize").value);
  fd.append("lora_rank",document.getElementById("loraRank").value);
  fd.append("lora_alpha",document.getElementById("loraAlpha").value);
  fd.append("save_interval",document.getElementById("loraSaveInterval").value);
  fd.append("output_name",document.getElementById("loraOutputName").value);
  fetch("/api/lora/train",{method:"POST",body:fd}).then(function(r){return r.json()}).then(function(d){
    showToast("训练已启动","success");
    document.getElementById("trainProgress").style.display="block";
    document.getElementById("startTrainBtn").style.display="none";
    document.getElementById("stopTrainBtn").style.display="inline-flex";
    pollTrainingStatus();
  }).catch(function(e){showToast("启动失败","error")});
});

document.getElementById("stopTrainBtn").addEventListener("click",function(){
  fetch("/api/lora/stop",{method:"POST"}).then(function(){
    showToast("训练已停止","info");
    document.getElementById("startTrainBtn").style.display="inline-flex";
    document.getElementById("stopTrainBtn").style.display="none";
  });
});

var trainPollTimer=null;
function pollTrainingStatus(){
  if(trainPollTimer)clearInterval(trainPollTimer);
  trainPollTimer=setInterval(function(){
    fetch("/api/lora/status").then(function(r){return r.json()}).then(function(s){
      document.getElementById("trainLog").textContent=s.log||"";
      document.getElementById("trainProgressFill").style.width=s.progress+"%";
      document.getElementById("trainProgressText").textContent="进度: "+s.progress+"%";
      if(!s.running){
        clearInterval(trainPollTimer);
        document.getElementById("startTrainBtn").style.display="inline-flex";
        document.getElementById("stopTrainBtn").style.display="none";
        if(s.error)showToast("训练出错: "+s.error,"error");
        else showToast("训练完成","success");
        loadCheckpoints();
      }
    });
  },3000);
}

document.getElementById("refreshCkptBtn").addEventListener("click",function(){loadCheckpoints()});

function loadCheckpoints(){
  fetch("/api/lora/checkpoints").then(function(r){return r.json()}).then(function(d){
    var c=document.getElementById("checkpointList");
    if(!d.checkpoints.length){c.innerHTML="<p>暂无检查点</p>";return}
    c.innerHTML=d.checkpoints.map(function(ck){
      return '<div class="audio-item"><span class="name">'+ck.name+'</span><span class="meta">'+ck.files.length+' 文件</span></div>';
    }).join("");
  });
}

// Batch download
document.getElementById("downloadAllBtn").addEventListener("click",function(){
  window.location.href="/api/audio/download-all";
});

// Model management
function loadModels(){
  fetch("/api/models").then(function(r){return r.json()}).then(function(d){
    var c=document.getElementById("modelList");
    c.innerHTML=d.models.map(function(m){
      return '<div class="audio-item"><span class="name">'+m.name+'</span><span class="meta">'+m.size_gb+'GB | '+(m.downloaded?"已下载":"未下载")+'</span></div>';
    }).join("");
  });
}
document.getElementById("refreshModelsBtn").addEventListener("click",function(){loadModels()});

// Init
checkStatus();setInterval(checkStatus,30000);loadPresetSelector();
loadCheckpoints();
