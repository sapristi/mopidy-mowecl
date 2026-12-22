import {
  ButtonGroup,
  Card,
  CardContent,
  CardMedia,
  Typography,
} from "@mui/material";

import { useMopidyImage } from "@/hooks";
import {
  AddToTLButton,
  PlayNowButton,
} from "@/components/panels/library/buttons";

export const AlbumCard = ({ name, uri }) => {
  const imageUrl = useMopidyImage(uri);
  return (
    <Card sx={{ width: 200 }}>
      <CardMedia component="img" image={imageUrl} />
      <CardContent>
        <Typography>{name}</Typography>
      </CardContent>
      <ButtonGroup
        sx={{ width: "100%", display: "flex", justifyContent: "center" }}
      >
        <PlayNowButton node={{ name, uri }} size="large" />
        <AddToTLButton node={{ name, uri }} size="large" />
      </ButtonGroup>
    </Card>
  );
};
