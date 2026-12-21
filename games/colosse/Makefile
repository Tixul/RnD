NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/rz.rel $(OBJ_DIR)/src/gfx.rel
.PHONY: all
all: bin/colosse.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/z80img.h src/son.h src/son.inc
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/colosse.ngc: $(OBJS) ngpc.lcf Makefile build/tex.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/colosse.ngc
	$(PYTHON) tools/mkheader.py bin/colosse.ngc 0x200040 COLOSSE
	$(PYTHON) tools/pad.py bin/colosse.ngc 4 bin/colosse.ngc
	$(PYTHON) tools/put_tex.py build/tex.bin bin/colosse.ngc 0x30000
