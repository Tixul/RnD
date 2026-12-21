NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/copper.rel
.PHONY: all
all: bin/z80-scroll-tables.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/song.h src/assets.h src/font.h src/z80prog.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/z80-scroll-tables.ngc: $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 Z80_COPRO
	$(PYTHON) tools/pad.py bin/main.ngc 4 bin/z80-scroll-tables.ngc
