NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
ROM = bin/secteurs.ngc
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/mur.rel $(OBJ_DIR)/src/lib.rel $(OBJ_DIR)/src/dma1.rel $(OBJ_DIR)/src/render.rel $(OBJ_DIR)/src/tex.rel $(OBJ_DIR)/src/hud.rel $(OBJ_DIR)/src/hudv.rel $(OBJ_DIR)/src/sol.rel $(OBJ_DIR)/src/sol_tex.rel $(OBJ_DIR)/src/geo.rel $(OBJ_DIR)/src/obj.rel $(OBJ_DIR)/src/objc.rel $(OBJ_DIR)/src/ecran.rel
.PHONY: all
all: $(ROM)
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/gen.h src/son.h src/son.inc src/font.h src/hud.h src/obj.h src/son_ids.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
$(ROM): $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 SECTEURS
	$(PYTHON) tools/pad.py bin/main.ngc 4 $(ROM)
