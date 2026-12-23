set $b = (unsigned char *)&__main_stack_base__
set $p = $b
while *$p == 0x55 && $p < (unsigned char *)&__main_stack_end__
  set $p = $p + 1
end
printf "ISR stack size %d free %d\n", (int)&__main_stack_end__ - (int)$b, (int)($p - $b)
set $q = &ch0.reglist.queue
set $n = $q->next
while $n != $q
  set $t = (thread_t *)((char *)$n - (unsigned long)&((thread_t *)0)->rqueue)
  set $p = (unsigned char *)$t->wabase
  set $b = $p
  while *$p == 0x55
    set $p = $p + 1
  end
  printf "%s prio %d free %d base %p\n", $t->name, $t->realprio, (int)($p - $b), $b
  set $n = $n->next
end
