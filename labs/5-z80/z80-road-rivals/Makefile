NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/dma2.rel $(OBJ_DIR)/src/zm.rel
.PHONY: all
all: bin/z80-road-rivals.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/z80-road-rivals.ngc: $(OBJS) ngpc.lcf Makefile build/tex.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 ROUTERIV
	$(PYTHON) tools/pad.py bin/main.ngc 4 bin/z80-road-rivals.ngc
	$(PYTHON) tools/put_tex.py build/tex.bin bin/z80-road-rivals.ngc 0x30000
