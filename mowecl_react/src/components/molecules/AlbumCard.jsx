import {
  ButtonGroup,
  Card,
  CardActionArea,
  CardContent,
  CardMedia,
  Typography,
} from "@mui/material";

import { useAppState, useMopidyImage } from "@/hooks";
import {
  AddToTLButton,
  PlayNowButton,
} from "@/components/panels/library/buttons";

export const AlbumCard = ({ name, uri }) => {
  const imageUrl = useMopidyImage(uri);
  const setAlbum = useAppState((state) => state.setAlbum);
  return (
    <Card sx={{ width: 200 }}>
      <CardActionArea onClick={() => setAlbum({ uri, name })}>
        <CardMedia component="img" image={imageUrl} />
        <CardContent>
          <Typography>{name}</Typography>
        </CardContent>
      </CardActionArea>
      <ButtonGroup
        sx={{ width: "100%", display: "flex", justifyContent: "center" }}
      >
        <PlayNowButton node={{ name, uri }} size="large" />
        <AddToTLButton node={{ name, uri }} size="large" />
      </ButtonGroup>
    </Card>
  );
};
