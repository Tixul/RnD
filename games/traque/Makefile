NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/win.rel $(OBJ_DIR)/src/fill.rel $(OBJ_DIR)/src/gfx.rel
.PHONY: all
all: bin/traque.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/son.h src/son.inc src/z80img.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/traque.ngc: $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/traque.ngc
	$(PYTHON) tools/mkheader.py bin/traque.ngc 0x200040 TRAQUE
	$(PYTHON) tools/pad.py bin/traque.ngc 4 bin/traque.ngc
