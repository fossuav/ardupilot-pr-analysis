### Summary

On an STM32L4+, once a flash page in bank two has been erased, the next erase of a bank one page erases the page at the same position in bank two instead. On PixFlamingo, the only L4+ board, bank one holds parameter storage (pages 5 and 6) and a Copter build reaches 1.5 MB, so a parameter save after a bank two erase would erase 4 KB of firmware. Erasing a bank two page set `FLASH_CR_BKER` and nothing cleared it; a bank one erase now clears it.

### Classification & Testing (check all that apply and add your own)

PixFlamingo Copter and its bootloader build. Not run on hardware: no L4+ board to hand.

### Description

Nothing erases bank two while the firmware runs on master, and a reset clears the bit, so this is latent: it becomes live with the first feature that erases bank two at run time, such as the spare-flash image in #35513. `stm32_flash_erasepage()` ORs `FLASH_CR_PER` and `FLASH_CR_BKER` into `FLASH->CR` rather than assigning it, which is how the bit outlived its erase; RM0432 has `BKER` select the bank of a page erase.
