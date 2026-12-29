(function(){
 var m=document.querySelector('.mnu');
 function t(open){if(!m)return;m.hidden=!open;document.body.style.overflow=open?'hidden':''}
 document.addEventListener('click',function(e){var b=e.target.closest('[data-a="menu"]');if(b){e.preventDefault();t(m&&m.hidden)}});
 document.addEventListener('keydown',function(e){if(e.key==='Escape')t(false)});
 var R=[[/planity\.com/,'Réserver (Planity)'],[/wa\.me/,'WhatsApp'],[/^tel:/,'Téléphone'],[/instagram\.com/,'Instagram'],[/google\.com\/maps/,'Itinéraire']];
 document.querySelectorAll('a[href]').forEach(function(a){var h=a.getAttribute('href');for(var i=0;i<R.length;i++){if(R[i][0].test(h)){a.setAttribute('data-umami-event',R[i][1]);break}}});
})();
