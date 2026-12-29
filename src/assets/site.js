(function(){
 var m=document.querySelector('.mnu');
 function t(open){if(!m)return;m.hidden=!open;document.body.style.overflow=open?'hidden':''}
 document.addEventListener('click',function(e){var b=e.target.closest('[data-a="menu"]');if(b){e.preventDefault();t(m&&m.hidden)}});
 document.addEventListener('keydown',function(e){if(e.key==='Escape')t(false)});
})();
