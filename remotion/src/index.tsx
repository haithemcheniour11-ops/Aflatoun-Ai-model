import React from "react";
import { Composition, registerRoot } from "remotion";
import { defaultShotProps, GenericShot } from "./Composition";

const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="GenericShot"
      component={GenericShot}
      durationInFrames={90}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultShotProps}
    />
    <Composition
      id="GenericShotLandscape"
      component={GenericShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={defaultShotProps}
    />
  </>
);

registerRoot(RemotionRoot);
