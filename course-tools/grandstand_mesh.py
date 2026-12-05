"""Vintage painted scaffolding stands with tread planks, aisles and rails.

Dimensions are metres, local positive X faces the course, and the stand rises
toward negative X. The editor mesh uses the same schema as the bridge props.
"""
import math
import numpy as np

ROW_DEPTH=.76
ROW_RISE=.31


def mesh(width, rows, floor, supports):
    if not (10<=width<=38 and 4<=rows<=14 and floor>=.4):
        raise ValueError("Invalid observation stand dimensions")
    vertices,normals,uv,green,boards=[],[],[],[],[]
    def quad(p,n,group):
        i=len(vertices)
        vertices.extend((np.array(p)*100).tolist())
        normals.extend([list(n)]*4)
        uv.extend(((0.,0.),(1.,0.),(1.,1.),(0.,1.)))
        group.extend((i,i+2,i+1,i,i+3,i+2))
    def box(x0,x1,y0,y1,z0,z1,group):
        if min(x1-x0,y1-y0,z1-z0)<=1e-7:return
        a,b,c,d=(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0)
        e,f,g,h=(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)
        for p,n in (((a,d,c,b),(0,0,-1)),((e,f,g,h),(0,0,1)),
                    ((a,b,f,e),(0,-1,0)),((c,d,h,g),(0,1,0)),
                    ((b,c,g,f),(1,0,0)),((d,a,e,h),(-1,0,0))):
            quad(p,n,group)
    depth=rows*ROW_DEPTH
    xfront=depth/2
    y0,y1=-width/2,width/2
    aisles=[0.] if width<21 else [-width*.21,width*.21]
    spans=[]; prev=y0+.19
    for a in aisles:
        spans.append((prev,a-.48))
        prev=a+.48
    spans.append((prev,y1-.19))
    for i in range(rows):
        x=xfront-i*ROW_DEPTH
        z=floor+i*ROW_RISE
        box(x-ROW_DEPTH+.014,x,y0,y1,z-.10,z,boards)
        box(x-.055,x,y0,y1,z-.14,z-.01,green)
        for a,b in spans:
            box(x-.55,x-.28,a,b,z+.33,z+.397,green)
            # Supporting legs for every bay, independent of the rise below.
            for y in np.linspace(a+.36,b-.36,num=max(2,int((b-a)/2.0))):
                box(x-.46,x-.40,y-.025,y+.025,z,z+.34,green)
        for y in aisles:
            if i<rows-1:
                box(x-ROW_DEPTH+.02,x-ROW_DEPTH+.32,y-.43,y+.43,z+.10,z+.155,boards)
        for y in (y0+.075,y1-.075):
            box(x-.68,x-.61,y-.025,y+.025,z,z+.92,green)
            box(x-ROW_DEPTH,x,y-.028,y+.028,z+.88,z+.94,green)
    back=-depth/2
    top=floor+(rows-1)*ROW_RISE
    box(back-.065,back+.018,y0,y1,top,top+1.03,green)
    # Modest dark fascia beneath the front edge; keep the rear scaffold open.
    box(xfront-.048,xfront+.015,y0,y1,floor-.62,floor+.025,green)
    for x,y,ground,deck in supports:
        box(x-.065,x+.065,y-.065,y+.065,ground,deck-.105,green)
        box(x-.15,x+.15,y-.15,y+.15,ground,ground+.09,boards)
    for x in (xfront-.18,0.,back+.19):
        i=min(rows-1,max(0,int((xfront-x)/ROW_DEPTH)))
        z=floor+i*ROW_RISE
        box(x-.085,x+.085,y0+.13,y1-.13,z-.25,z-.12,green)
    # Ground access stairs facing the ends at the plaza side. Bare paint on
    # fascia and legs, darker desaturated tread surface and footing blocks.
    for sign in (-1,1):
        for i in range(4):
            outer=y1+(i+.15)*.29
            lo,hi=sorted((sign*(outer-.29),sign*outer))
            z=floor-(i+1)*.13
            box(xfront-1.04,xfront-.08,lo,hi,z-.10,z,boards)
    if len(vertices)>50000:raise ValueError("Stand mesh exceeds engine budget")
    return dict(vertices_cm=vertices,normals=normals,uv=uv,triangles=green+boards,
                stone_index_count=len(green),schema_version=1)
