const $ = id => document.getElementById(id);
let mode='login', currentConversation=null, user=null;
const api = async (path, options={}) => {
  const method=(options.method||'GET').toUpperCase();
  const csrf=document.cookie.split('; ').find(row=>row.startsWith('csrf_access_token='))?.split('=').slice(1).join('=');
  const headers={'Content-Type':'application/json',...(options.headers||{})};
  if(csrf && ['POST','PATCH','PUT','DELETE'].includes(method)) headers['X-CSRF-TOKEN']=decodeURIComponent(csrf);
  const response=await fetch('/api'+path,{credentials:'same-origin',...options,method,headers});
  const payload=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(payload.error||'Request failed.'); return payload;
};
function showAuth(){ $('auth-screen').classList.remove('hidden'); $('app-screen').classList.add('hidden'); }
function showApp(){ $('auth-screen').classList.add('hidden'); $('app-screen').classList.remove('hidden'); }
function setMode(next){mode=next; $('login-tab').classList.toggle('active',mode==='login');$('register-tab').classList.toggle('active',mode==='register');$('name-wrap').classList.toggle('hidden',mode!=='register');$('name').required=mode==='register';$('auth-submit').textContent=mode==='login'?'Log in':'Create account';$('auth-error').textContent='';}
$('login-tab').onclick=()=>setMode('login');$('register-tab').onclick=()=>setMode('register');
$('auth-form').onsubmit=async e=>{e.preventDefault();$('auth-error').textContent='';try{const data={email:$('email').value,password:$('password').value};if(mode==='register')data.name=$('name').value;const result=await api('/auth/'+(mode==='login'?'login':'register'),{method:'POST',body:JSON.stringify(data)});await startApp(result.user);}catch(err){$('auth-error').textContent=err.message;}};
async function startApp(profile){user=profile;$('account-name').textContent=profile.name;$('account-email').textContent=profile.email;showApp();await loadConversations();}
$('logout').onclick=async()=>{try{await api('/auth/logout',{method:'POST'});}finally{currentConversation=null;showAuth();}};
async function loadConversations(){const data=await api('/conversations');const nav=$('conversation-list');nav.replaceChildren();data.conversations.forEach(c=>{const b=document.createElement('button');b.className='conversation '+(c.id===currentConversation?'selected':'');b.textContent=c.title;b.onclick=()=>openConversation(c.id);b.oncontextmenu=async e=>{e.preventDefault();const title=prompt('Rename conversation:',c.title);if(title){try{await api('/conversations/'+c.id,{method:'PATCH',body:JSON.stringify({title})});await loadConversations();}catch(err){alert(err.message);}}};nav.append(b);});}
function renderMessages(messages){const box=$('chat-content');box.replaceChildren();if(!messages.length){showWelcome();return;}messages.forEach(m=>appendMessage(m.role,m.content));box.scrollTop=box.scrollHeight;}
function showWelcome(){const box=$('chat-content');box.innerHTML='<div class="welcome"><div class="welcome-icon">✦</div><h1>What can I help with?</h1><p>Your AI workspace starts here.</p><div class="suggestions"><button data-prompt="Explain a complex topic in simple terms.">Explain a topic</button><button data-prompt="Help me brainstorm creative ideas.">Brainstorm ideas</button><button data-prompt="Help me write a professional email.">Write something</button></div></div>';box.querySelectorAll('[data-prompt]').forEach(b=>b.onclick=()=>{$('message-input').value=b.dataset.prompt;$('message-input').focus();});}
function appendMessage(role,content){const wrap=document.createElement('article');wrap.className='message '+role;const label=document.createElement('b');label.textContent=role==='user'?'You':'Nexora';const text=document.createElement('p');text.textContent=content;wrap.append(label,text);$('chat-content').append(wrap);}
async function openConversation(id){try{const d=await api('/conversations/'+id);currentConversation=id;renderMessages(d.conversation.messages);await loadConversations();}catch(err){alert(err.message);}}
async function newConversation(){try{const d=await api('/conversations',{method:'POST',body:JSON.stringify({})});currentConversation=d.conversation.id;showWelcome();await loadConversations();$('message-input').focus();}catch(err){alert(err.message);}}
$('new-chat').onclick=newConversation;$('mobile-new').onclick=newConversation;
$('message-form').onsubmit=async e=>{e.preventDefault();const content=$('message-input').value.trim();if(!content)return;if(!currentConversation)await newConversation();$('message-input').value='';try{await api('/conversations/'+currentConversation+'/messages',{method:'POST',body:JSON.stringify({role:'user',content})});appendMessage('user',content);const placeholder=document.createElement('article');placeholder.className='message assistant';placeholder.textContent='Phase 1 stores conversations. AI response generation is added in Phase 2.';$('chat-content').append(placeholder);await loadConversations();}catch(err){alert(err.message);}};
$('message-input').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();$('message-form').requestSubmit();}});
(async()=>{try{const d=await api('/auth/me');await startApp(d.user);}catch(_){showAuth();}})();
