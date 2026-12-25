"""Render actual native cell-centre fields; never synthesize CFD results."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from vtkmodules.vtkFiltersCore import vtkCellCenters
from vtkmodules.util.numpy_support import vtk_to_numpy
from arus.viewer import load_data
def main():
    grid=load_data(Path(sys.argv[1]));out=Path(sys.argv[2])
    c=vtkCellCenters();c.SetInputData(grid);c.Update()
    pos=vtk_to_numpy(c.GetOutput().GetPoints().GetData())*1000
    f={k:vtk_to_numpy(grid.GetCellData().GetArray(k)) for k in ("temperature","velocity_x","pressure","zone")}
    zs=np.unique(np.round(pos[:,2],7));z=zs[len(zs)//2];mask=np.isclose(pos[:,2],z,atol=1e-6)
    xs=np.unique(np.round(pos[mask,0],7));ys=np.unique(np.round(pos[mask,1],7))
    def mat(v):
        a=np.zeros((len(ys),len(xs)))
        a[np.searchsorted(ys,np.round(pos[mask,1],7)),np.searchsorted(xs,np.round(pos[mask,0],7))]=v[mask]
        return a
    fig=plt.figure(figsize=(13,9),facecolor="#f2eee2")
    gs=fig.add_gridspec(4,2,height_ratios=[.28,1,1,1.22],hspace=.53,wspace=.3,left=.09,right=.90,top=.93,bottom=.10)
    fig.text(.09,.96,"ARUS  1.0   /   PLATE & FRAME",fontsize=24,weight="bold",color="#19222b")
    ax=fig.add_subplot(gs[0,:]);ax.axis("off");ax.text(0,.5,"Native FoehnCraft 2.3.0 • smooth counterflow passage pair • 5,600 cells • near-mid-width slice",fontsize=12,color="#30424e")
    for row,key,lab,cmap,lo,hi in [(1,"temperature","Temperature (K)","turbo",300,340),(2,"velocity_x","Axial velocity (m/s)","RdBu_r",-.024,.024)]:
        a=fig.add_subplot(gs[row,:]);data=mat(f[key]);im=a.imshow(data,origin="lower",extent=(0,200,0,7),aspect="auto",interpolation="nearest",cmap=cmap,vmin=lo,vmax=hi)
        for j in (3,4):a.axhline(j,color="white",lw=.9,ls="--")
        a.set_ylabel("Gap direction (mm)");a.set_yticks([0,3,4,7]);a.set_xlabel("Axial direction (mm)");a.set_title(lab,loc="left",weight="bold")
        cb=fig.colorbar(im,ax=a,orientation="vertical",pad=.015,shrink=.9)
        a.text(3,1.5,"HOT →",ha="left",va="center",fontsize=9,color="#fff",weight="bold",bbox=dict(facecolor="#8b2b20",alpha=.85,edgecolor="none",pad=2))
        a.text(197,5.5,"← COLD",ha="right",va="center",fontsize=9,color="#fff",weight="bold",bbox=dict(facecolor="#173d75",alpha=.85,edgecolor="none",pad=2))
    a=fig.add_subplot(gs[3,0]);b=fig.add_subplot(gs[3,1])
    for name,color,sel in [("Hot","#b43c20",pos[:,1]<3),("Cold","#205ea3",pos[:,1]>4)]:
        x=[];t=[];p=[]
        for xi in np.unique(np.round(pos[:,0],7)):
            mask=sel & np.isclose(pos[:,0],xi,atol=1e-6)
            weights=np.abs(f["velocity_x"][mask]);x.append(xi)
            t.append(np.average(f["temperature"][mask],weights=weights));p.append(np.mean(f["pressure"][mask]))
        a.plot(x,t,color=color,lw=2.4,label=name);b.plot(x,p,color=color,lw=2.4,label=name)
    for ax,title,yl in [(a,"Velocity-weighted stream temperature","K"),(b,"Mean stream static pressure","Pa (gauge)")]:
        ax.set_title(title,loc="left",weight="bold",fontsize=11);ax.set_xlabel("Axial distance (mm)");ax.set_ylabel(yl);ax.grid(alpha=.25);ax.legend(frameon=False)
    fig.text(.09,.028,"Cross-sectional gap exaggerated for visibility; straight smooth plate, adiabatic outer walls. No industrial performance rating.",fontsize=10,color="#30424e")
    fig.savefig(out,dpi=150,bbox_inches="tight",facecolor=fig.get_facecolor())
if __name__=="__main__":main()
