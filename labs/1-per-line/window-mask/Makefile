NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/win.rel $(OBJ_DIR)/src/fill.rel
.PHONY: all
all: bin/window-mask.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/image.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/window-mask.ngc: $(OBJS) ngpc.lcf Makefile build/bake.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 FENETRE_LG
	$(PYTHON) tools/pad.py bin/main.ngc 4 bin/window-mask.ngc
	$(PYTHON) tools/bake.py bin/window-mask.ngc build/bake.bin 0x40000
