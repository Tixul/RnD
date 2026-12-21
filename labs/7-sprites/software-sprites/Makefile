NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/kernels.rel $(OBJ_DIR)/src/fast_fragment.rel $(OBJ_DIR)/src/geometry.rel $(OBJ_DIR)/src/motion.rel
.PHONY: all
all: bin/software-sprites.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/atlas.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/software-sprites.ngc: $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 PHASE_SPRITE
	$(PYTHON) tools/pad.py bin/main.ngc 4 bin/software-sprites.ngc
