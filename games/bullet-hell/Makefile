NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/kernels.rel
.PHONY: all
all: bin/bullet-hell.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/bullet-hell.ngc: $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/bullet-hell.ngc
	$(PYTHON) tools/mkheader.py bin/bullet-hell.ngc 0x200040 BULLET_HELL
	$(PYTHON) tools/pad.py bin/bullet-hell.ngc 4 bin/bullet-hell.ngc
